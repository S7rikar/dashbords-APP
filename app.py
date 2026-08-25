import os
import werkzeug.utils
from flask import Flask, request, jsonify, render_template, send_from_directory, send_file
from flask_cors import CORS
from dotenv import load_dotenv

from services.dashboard_builder import DashboardBuilder
from services.file_parser import FileParser

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'data', 'uploads')
SAMPLE_FOLDER = os.path.join(BASE_DIR, 'data', 'samples')
ALLOWED_EXTENSIONS = {'csv', 'xlsx', 'xls'}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(SAMPLE_FOLDER, exist_ok=True)

app = Flask(__name__, template_folder='templates', static_folder='static')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50 MB limit
CORS(app)

# Store latest active file reference for live refresh
ACTIVE_FILE_CONTEXT = {
    'filepath': os.path.join(SAMPLE_FOLDER, 'sales_performance.csv'),
    'sheet_name': 'Sheet1'
}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'status': 'error', 'message': 'No file submitted in request'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'status': 'error', 'message': 'No file selected'}), 400
    
    if file and allowed_file(file.filename):
        filename = werkzeug.utils.secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        sheet_name = request.form.get('sheet_name', None)

        try:
            payload = DashboardBuilder.build_dashboard(filepath, sheet_name=sheet_name)
            ACTIVE_FILE_CONTEXT['filepath'] = filepath
            ACTIVE_FILE_CONTEXT['sheet_name'] = payload['selected_sheet']
            return jsonify(payload)
        except Exception as e:
            return jsonify({'status': 'error', 'message': str(e)}), 500
    else:
        return jsonify({'status': 'error', 'message': 'Invalid file type. Allowed: .csv, .xlsx, .xls'}), 400

@app.route('/api/sheets', methods=['POST'])
def get_sheets():
    data = request.get_json() or {}
    filename = data.get('filename')
    if not filename:
        return jsonify({'status': 'error', 'message': 'Filename is required'}), 400
    
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], werkzeug.utils.secure_filename(filename))
    if not os.path.exists(filepath):
        return jsonify({'status': 'error', 'message': 'File not found'}), 404
    
    try:
        sheets = FileParser.get_sheet_names(filepath)
        return jsonify({'status': 'success', 'sheets': sheets})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/switch-sheet', methods=['POST'])
def switch_sheet():
    data = request.get_json() or {}
    filename = data.get('filename')
    sheet_name = data.get('sheet_name')
    
    if not filename or not sheet_name:
        return jsonify({'status': 'error', 'message': 'Filename and sheet_name required'}), 400

    filepath = os.path.join(app.config['UPLOAD_FOLDER'], werkzeug.utils.secure_filename(filename))
    if not os.path.exists(filepath):
        # Check sample folder
        filepath = os.path.join(SAMPLE_FOLDER, werkzeug.utils.secure_filename(filename))

    if not os.path.exists(filepath):
        return jsonify({'status': 'error', 'message': 'File not found'}), 404

    try:
        payload = DashboardBuilder.build_dashboard(filepath, sheet_name=sheet_name)
        ACTIVE_FILE_CONTEXT['filepath'] = filepath
        ACTIVE_FILE_CONTEXT['sheet_name'] = sheet_name
        return jsonify(payload)
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/sample-data/<sample_id>', methods=['GET'])
def get_sample_data(sample_id):
    sample_map = {
        'sales': 'sales_performance.csv',
        'hr': 'hr_analytics.csv',
        'tech': 'tech_metrics.csv'
    }
    
    filename = sample_map.get(sample_id)
    if not filename:
        return jsonify({'status': 'error', 'message': 'Unknown sample dataset'}), 404
    
    filepath = os.path.join(SAMPLE_FOLDER, filename)
    try:
        payload = DashboardBuilder.build_dashboard(filepath)
        ACTIVE_FILE_CONTEXT['filepath'] = filepath
        ACTIVE_FILE_CONTEXT['sheet_name'] = payload['selected_sheet']
        return jsonify(payload)
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/refresh', methods=['GET'])
def refresh_dashboard():
    """
    Live Refresh endpoint: Reloads the active file and recalculates dashboard payload.
    """
    filepath = ACTIVE_FILE_CONTEXT.get('filepath')
    sheet_name = ACTIVE_FILE_CONTEXT.get('sheet_name')
    
    if not filepath or not os.path.exists(filepath):
        filepath = os.path.join(SAMPLE_FOLDER, 'sales_performance.csv')
    
    try:
        payload = DashboardBuilder.build_dashboard(filepath, sheet_name=sheet_name)
        return jsonify(payload)
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/export-csv', methods=['POST'])
def export_csv():
    filepath = ACTIVE_FILE_CONTEXT.get('filepath')
    sheet_name = ACTIVE_FILE_CONTEXT.get('sheet_name')
    
    if not filepath or not os.path.exists(filepath):
        return jsonify({'status': 'error', 'message': 'No active file to export'}), 404
        
    return send_file(filepath, as_attachment=True)

if __name__ == '__main__':
    print("Starting AI-Powered Excel Dashboard Generator backend on http://127.0.0.1:5000")
    app.run(host='127.0.0.1', port=5000, debug=False)
