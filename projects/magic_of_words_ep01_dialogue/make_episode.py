# One-time writer for episode.json (the editable source of truth).
import json
N, T, F = "hm_omega", "hm_psi", "hm_omega"
def shot(id, treat, bg, en, hi, say=None, voice=N, speed=128, hold=3.0, em=(), size=62,
         music=0.0, sfx=(), why="", delivery="", camera="slow push 1.00 to 1.06"):
    return dict(id=id, treatment=treat, bg=bg, en=en, hi=hi, say=say if say is not None else hi,
                voice=voice, speed=speed, hold=hold, emphasis=list(em), size=size, music=music,
                sfx=[list(x) for x in sfx], why=why, delivery=delivery, camera=camera)
S = [
 shot("s00","title","title","The Time Machine, by H. G. Wells. Chapter I.","द टाइम मशीन\nH. G. Wells\nअध्याय एक",
      say="एच. जी. वेल्स। द टाइम मशीन। पहला अध्याय।", hold=2, size=84, sfx=[("page",.3)], why="Open a book, not a trailer.", delivery="low, unhurried"),
 shot("s01","sentence","page","The Time Traveller (for so it will be convenient to speak of him) was expounding a recondite matter to us.",
      "टाइम ट्रैवलर (उसके बारे में बात करने के लिए यही नाम सुविधाजनक रहेगा) हमें एक गूढ़ विषय समझा रहा था।",
      say="टाइम ट्रैवलर, उसके बारे में बात करने के लिए यही नाम सुविधाजनक रहेगा, हमें एक गूढ़ विषय समझा रहा था।",
      em=["गूढ़"], why="Read the first sentence as a book page.", delivery="intimate, as if remembering"),
 shot("s02","sentence","lamp","His grey eyes shone and twinkled, and his usually pale face was flushed and animated.",
      "उसकी धूसर आँखें चमक और झिलमिला रही थीं, और आमतौर पर पीला रहने वाला उसका चेहरा सुर्ख़ और जोश से भरा था।",
      em=["चमक","झिलमिला","सुर्ख़"], why="Light carries his excitement; no face is shown.", delivery="warmer on चमक"),
 shot("s03","sentence","glass","The fire burnt brightly, and the soft radiance of the incandescent lights in the lilies of silver caught the bubbles that flashed and passed in our glasses.",
      "आग तेज़ जल रही थी, और चाँदी के lily-आकार के दीपों में लगी incandescent बत्तियों की कोमल आभा, हमारे गिलासों में कौंधकर गुज़रते बुलबुलों पर पड़ रही थी।",
      say="आग तेज़ जल रही थी, और चाँदी के लिली आकार के दीपों में लगी इनकैन्डेसेंट बत्तियों की कोमल आभा, हमारे गिलासों में कौंधकर गुज़रते बुलबुलों पर पड़ रही थी।",
      em=["आभा","बुलबुलों"], speed=122, hold=3.5, size=58, sfx=[("chime",5.0)], why="The most visual sentence.", delivery="slow, savour आभा"),
 shot("s04","sentence","chairs","Our chairs, being his patents, embraced and caressed us rather than submitted to be sat upon, and there was that luxurious after-dinner atmosphere, when thought runs gracefully free of the trammels of precision.",
      "हमारी कुर्सियाँ, जो उसी के पेटेंट थीं, महज़ बैठने के लिए ख़ुद को पेश नहीं करती थीं, बल्कि हमें बाँहों में भरकर सहलाती थीं; और भोजन के बाद का वह आरामदेह माहौल था, जब विचार बारीकी के बंधनों से मुक्त होकर बड़ी सहजता से दौड़ते हैं।",
      em=["सहलाती","मुक्त"], speed=125, hold=4, size=54, music=.5, why="Ease; music enters.", delivery="relaxed, a little amused"),
 shot("s05","sentence","finger","And he put it to us in this way, marking the points with a lean forefinger, as we sat and lazily admired his earnestness over this new paradox (as we thought it) and his fecundity.",
      "और उसने अपनी पतली तर्जनी से एक-एक बात पर ज़ोर देते हुए हमें यह इस तरह समझाया, जबकि हम आराम से बैठे उसकी लगन और उर्वर कल्पना को सराह रहे थे, इस नए paradox पर (जैसा कि हमने उसे समझा था)।",
      say="और उसने अपनी पतली तर्जनी से, एक-एक बात पर ज़ोर देते हुए, हमें यह इस तरह समझाया। जबकि हम आराम से बैठे, उसकी लगन और उर्वर कल्पना को सराह रहे थे। इस नए पैराडॉक्स पर। जैसा कि हमने उसे समझा था।",
      em=["तर्जनी","paradox"], speed=122, size=56, music=.5, why="Order is rearranged so the Hindi ends on the narrator's doubt.", delivery="drop the voice at the end"),
 shot("s06","phrase","quiet","(as we thought it)","(जैसा कि हमने\nउसे समझा था)", say="", hold=4.5, size=80,
      why="The hidden turn: the narrator sees it differently now.", delivery="silence", camera="still"),
 shot("s07","word","quiet","paradox","paradox\nऐसी बात जो उलटी लगे,\nफिर भी सोचने पर मजबूर करे", say="", hold=5, em=["paradox"], size=60,
      why="One optional gloss, clearly ours and not Wells's.", delivery="silence", camera="still"),
 shot("d01","sentence","traveller","You must follow me carefully. I shall have to controvert one or two ideas that are almost universally accepted. The geometry, for instance, they taught you at school is founded on a misconception.",
      "“तुम्हें मेरी बात ध्यान से समझनी होगी। मुझे एक-दो ऐसे विचारों का खंडन करना पड़ेगा, जिन्हें लगभग सभी मानते हैं। मसलन, जो geometry तुम्हें स्कूल में पढ़ाई गई, वह एक गलत धारणा पर टिकी है।”",
      say="तुम्हें मेरी बात ध्यान से समझनी होगी। मुझे एक दो ऐसे विचारों का खंडन करना पड़ेगा, जिन्हें लगभग सभी मानते हैं। मसलन, जो ज्योमेट्री तुम्हें स्कूल में पढ़ाई गई, वह एक गलत धारणा पर टिकी है।",
      voice=T, speed=140, em=["geometry","गलत"], size=56, music=.35, why="His voice arrives.", delivery="eager, precise"),
 shot("d02","sentence","room","Is not that rather a large thing to expect us to begin upon? said Filby, an argumentative person with red hair.",
      "“क्या शुरुआत में ही हमसे यह मान लेने की उम्मीद करना कुछ ज़्यादा नहीं है?” लाल बालों वाले, बहसप्रिय Filby ने कहा।",
      say="क्या शुरुआत में ही हमसे यह मान लेने की उम्मीद करना कुछ ज़्यादा नहीं है? लाल बालों वाले, बहसप्रिय फ़िल्बी ने कहा।",
      voice=F, speed=145, em=["Filby"], music=.2, why="Show the room as someone else speaks.", delivery="quicker, challenging"),
 shot("d03","sentence","traveller","I do not mean to ask you to accept anything without reasonable ground for it. You will soon admit as much as I need from you.",
      "“मैं तुमसे बिना किसी उचित आधार के कुछ भी मान लेने को नहीं कहता। जितना मुझे चाहिए, उतना तुम जल्द ही ख़ुद मान लोगे।”",
      voice=T, speed=135, em=["आधार"], music=.35, why="Calm confidence.", delivery="slower, assured"),
 shot("d04","sentence","line","You know of course that a mathematical line, a line of thickness nil, has no real existence. They taught you that? Neither has a mathematical plane. These things are mere abstractions.",
      "“तुम जानते ही हो कि mathematical line, यानी शून्य मोटाई वाली रेखा, का कोई वास्तविक अस्तित्व नहीं होता। तुम्हें यही पढ़ाया गया था न? mathematical plane का भी नहीं होता। ये केवल abstractions हैं।”",
      say="तुम जानते ही हो कि मैथमैटिकल लाइन, यानी शून्य मोटाई वाली रेखा, का कोई वास्तविक अस्तित्व नहीं होता। तुम्हें यही पढ़ाया गया था न? मैथमैटिकल प्लेन का भी नहीं होता। ये केवल ऐब्स्ट्रैक्शन्स हैं।",
      voice=T, speed=130, hold=4, em=["abstractions","mathematical"], size=54, why="A single thin line, then nothing.", delivery="pause after न?"),
]
# Silent reading pages: the whole opening paragraph, split so type stays large.
def page(id, ids, hold):
    text = " ".join(next(s["hi"] for s in S if s["id"] == i) for i in ids)
    en = " ".join(next(s["en"] for s in S if s["id"] == i) for i in ids)
    return shot(id,"paragraph","page",en,text,say="",hold=hold,size=50,music=.3,sfx=[("page",.1)],
                why="The viewer reads alone.",delivery="silence",camera="still")
S[8:8] = [page("p01",["s01","s02","s03"],22), page("p02",["s04","s05"],25)]
json.dump({"schema":"mow-episode/1","title":"The Time Machine - Chapter I, opening","fps":30,"shots":S},
          open(__file__.replace("make_episode.py","episode.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=1)
