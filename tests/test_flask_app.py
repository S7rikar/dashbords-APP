import os
import sys
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))


from app import app, ACTIVE_FILE_CONTEXT

def test_flask_db_flow():
    client = app.test_client()
    
    # 1. Test index page
    res_index = client.get('/')
    assert res_index.status_code == 200

    # 2. Test upload of Synthetic_Sample_Data.xlsx
    sample_path = os.path.join(os.path.dirname(__file__), '..', 'data', 'uploads', 'Synthetic_Sample_Data.xlsx')
    assert os.path.exists(sample_path)

    with open(sample_path, 'rb') as f:
        res_upload = client.post('/api/upload', data={'file': (f, 'Synthetic_Sample_Data.xlsx')}, content_type='multipart/form-data')

    if res_upload.status_code != 200:
        print('Upload failed:', res_upload.status_code, res_upload.data.decode('utf-8'))
    assert res_upload.status_code == 200

    data = json.loads(res_upload.data)
    assert data['status'] == 'success'
    assert data['is_db_dashboard'] is True
    assert data['summary_kpis']['headcount'] == 181

    # 3. Test recalculate endpoint (filter LOB = KO-FF, Site = PH)
    recalc_body = {
        'selected_lobs': ['KO-FF'],
        'selected_sites': ['PH'],
        'selected_tenures': ['61 Days and above'],
        'prod_weight': 65.0,
        'qa_weight': 35.0
    }
    res_recalc = client.post('/api/db/recalculate', data=json.dumps(recalc_body), content_type='application/json')
    assert res_recalc.status_code == 200
    data_recalc = json.loads(res_recalc.data)
    assert data_recalc['status'] == 'success'
    assert data_recalc['summary_kpis']['total_records'] < data['summary_kpis']['total_records']
    assert len(data_recalc['charts']) == 3

    print("[SUCCESS] Flask app endpoints verified successfully!")

if __name__ == '__main__':
    test_flask_db_flow()
