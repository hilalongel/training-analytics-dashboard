"""Read-only smoke tests against the locally running synthetic API."""
import requests

base = 'http://127.0.0.1:8000'
values = dict(query='SYN-E0001', start_date='2025-01-01', end_date='2026-12-31',
              historical_end='2026-12-31', recent_start='2026-10-01', recent_end='2026-12-31',
              previous_start='2026-07-01', previous_end='2026-09-30', peak_start='2026-04-01',
              peak_next_month='2026-05-01', selected_ids=[1,2], reference_date='2026-12-31')
if __name__ == '__main__':
    paths = requests.get(base+'/openapi.json', timeout=20).json()['paths']
    for path, spec in paths.items():
        params = {p['name']:values[p['name']] for p in spec['get'].get('parameters',[])
                  if p.get('required') and p['in']=='query'}
        result = requests.get(base+path.replace('{employee_id}','1'), params=params, timeout=20)
        result.raise_for_status()
        payload = result.json()
        if path=='/kpis':
            assert payload['total_trainings']==14400 and payload['completed']==12925
        if path=='/employees/search':
            assert payload[0]['employee_code']=='SYN-E0001'
        print('OK',path)
    print('Endpoints checked:',len(paths))
