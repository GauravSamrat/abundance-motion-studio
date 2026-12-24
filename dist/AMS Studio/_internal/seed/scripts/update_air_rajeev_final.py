import json
data = json.load(open('projects/air_rajeev_hostel.json'))
data['project']['name'] = 'Air Rajeev Hostel | Apna Sa Ghar'
data['project']['output'] = 'air_rajeev_hostel.mp4'
data['brand'] = {'background': '#0A151D', 'foreground': '#FFFFFF', 'accent': '#D9AD62'}
json.dump(data, open('projects/air_rajeev_hostel.json', 'w'), indent=2)
