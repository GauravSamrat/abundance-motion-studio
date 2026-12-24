import json
data = json.load(open('projects/air_rajeev_hostel.json'))
data['scenes'] = [
    {'id': 's1_title', 'template': 'cinematic_title', 'duration': 8.0, 'title': 'Air Rajeev Hostel', 'subtitle': 'Apna sa ghar'},
    {'id': 's2_emotional_flow', 'template': 'kinetic_text', 'duration': 10.0, 'words': ['Naya', 'Shehar', 'Anjaan', 'Raaste']},
    {'id': 's3_belonging', 'template': 'kinetic_text', 'duration': 10.0, 'words': ['Sukoon', 'Apnapan', 'Mila', 'Yahan']},
    {'id': 's4_finale', 'template': 'cinematic_title', 'duration': 10.0, 'title': 'Air Rajeev Hostel', 'subtitle': 'Aaj hi aayein'}
]
json.dump(data, open('projects/air_rajeev_hostel.json', 'w'), indent=2)
