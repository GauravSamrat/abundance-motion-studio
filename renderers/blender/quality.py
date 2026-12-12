"""Apply the resolved Cycles budget and report the effective settings."""
import bpy
import _cycles

from cycles_devices import select


def configure(scene, job):
    backend = job.get("device", "cpu")
    identity = select(scene, backend)
    expected = job.get("device_identity", {})
    if identity is not None and expected and identity["fingerprint"] != expected.get("fingerprint"):
        raise RuntimeError("The selected Cycles device changed after capability probing")
    cycles = scene.cycles
    cycles.samples = job["samples"]
    cycles.seed = 42
    cycles.use_animated_seed = False
    cycles.use_adaptive_sampling = job.get("adaptive", False)
    cycles.adaptive_threshold = job.get("threshold", .12)
    cycles.adaptive_min_samples = min(4, cycles.samples)
    cycles.time_limit = 0
    if "bounces" in job:
        budget = job["bounces"]
        cycles.max_bounces = budget
        cycles.diffuse_bounces = min(3, budget)
        cycles.glossy_bounces = min(4, budget)
        cycles.transmission_bounces = min(4, budget)
        cycles.transparent_max_bounces = min(8, budget)
        cycles.volume_bounces = 0
    cycles.use_denoising = job.get("denoise", False) and getattr(_cycles, "with_openimagedenoise", False)
    if cycles.use_denoising:
        cycles.denoiser = "OPENIMAGEDENOISE"
        if hasattr(cycles, "denoising_use_gpu"):
            cycles.denoising_use_gpu = False
    denoiser = "none"
    if cycles.use_denoising:
        denoiser = "OpenImageDenoise"
    elif job.get("denoise"):
        guided = job.get("guided_denoise", False)
        add_spatial_filter(scene, guided)
        denoiser = "albedo/normal-guided bilateral" if guided else "compositor bilateral"
    textures = []
    for image in bpy.data.images:
        if image.type != "IMAGE" or not image.users or not max(image.size):
            continue
        size = list(image.size)
        limit = job.get("texture_limit")
        if limit and max(size) > limit:
            image.scale(*(max(1, round(n * limit / max(size))) for n in size))
        textures.append(dict(name=image.name, original=size, effective=list(image.size)))
    return dict(device=cycles.device, backend=backend, device_identity=identity,
                threads=scene.render.threads, denoiser=denoiser,
                adaptive=cycles.use_adaptive_sampling, threshold=cycles.adaptive_threshold,
                min_samples=cycles.adaptive_min_samples, samples=cycles.samples,
                bounces={field: getattr(cycles, field + "_bounces") for field in
                         ("max", "diffuse", "glossy", "transmission", "volume")},
                transparent_bounces=cycles.transparent_max_bounces,
                size=job["size"], textures=textures)


def add_spatial_filter(scene, guided):
    existing = scene.render.use_compositing
    scene.render.use_compositing = scene.use_nodes = True
    tree = scene.node_tree
    if not existing:
        tree.nodes.clear()
        layers = tree.nodes.new("CompositorNodeRLayers")
        output = tree.nodes.new("CompositorNodeComposite")
        tree.links.new(layers.outputs["Image"], output.inputs["Image"])
    output = next(node for node in tree.nodes if node.type == "COMPOSITE")
    source = output.inputs["Image"].links[0].from_socket
    denoise = tree.nodes.new("CompositorNodeBilateralblur")
    guide = source
    if guided:
        layer = bpy.context.view_layer
        layer.use_pass_diffuse_color = layer.use_pass_normal = True
        layers = next(node for node in tree.nodes if node.type == "R_LAYERS")
        edges = tree.nodes.new("CompositorNodeMixRGB")
        edges.inputs[0].default_value = .35
        tree.links.new(layers.outputs["DiffCol"], edges.inputs[1])
        tree.links.new(layers.outputs["Normal"], edges.inputs[2])
        guide = edges.outputs["Image"]
    denoise.iterations = 1 if guided else 2
    denoise.sigma_color = .13 if guided else .27
    denoise.sigma_space = 1.35 if guided else 1.5
    tree.links.new(source, denoise.inputs["Image"])
    tree.links.new(guide, denoise.inputs["Determinator"])
    tree.links.new(denoise.outputs["Image"], output.inputs["Image"])
