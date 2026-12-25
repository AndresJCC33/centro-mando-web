import json,time,urllib.request
for i in range(1):
    r=json.load(urllib.request.urlopen('https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard'))
    for e in r['events']:
        if 'PHI' in e['shortName']: print('SON',time.strftime('%H:%M:%S'),e['id'],e['date'],e['status']['type']['name'],e['status']['type']['shortDetail'],[(c['team']['abbreviation'],c['score']) for c in e['competitions'][0]['competitors']],(e['competitions'][0].get('situation') or {}).get('lastPlay',{}).get('text'))
