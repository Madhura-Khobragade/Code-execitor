from flask import Flask, request, jsonify
from flask_cors import CORS
import sys
import io
from datetime import datetime
import subprocess
import os
import json
import lxml.etree as etree # For XML validation
import shutil

app = Flask(__name__)
# The Master Key: Allowing frontend to talk to backend
# This is the "Universal Permission" setting
CORS(app, resources={r"/*": {
    "origins": "*",
    "methods": ["GET", "POST", "DELETE", "OPTIONS"],
    "allow_headers": ["Content-Type", "Authorization", "Access-Control-Allow-Origin"]
}})

# Centralized History Database
history_db = [
    {
        "id": "1", 
        "name": "initial_test.py", 
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"), 
        "content": "print('Welcome to CODE.EXE')"
    }
]

@app.route('/')
def home():
    return "Backend is Live and Running!"

@app.route('/history', methods=['GET'])
def get_history():
    # Returns the full list of saved files
    return jsonify(history_db)

@app.route('/run', methods=['POST', 'OPTIONS'])
def run_code():
    if request.method == 'OPTIONS':
        return jsonify({"status": "ok"}), 200

    data = request.json
    user_code = data.get('code', '')
    user_prompt = data.get('prompt', '')
    language = data.get('lang', 'python')
    
    # Generate unique ID and save to history
    unique_run_id = datetime.now().strftime("%H%M%S")
    new_id = str(len(history_db) + 1)
    history_db.append({
        "id": new_id,
        "name": f"code_{unique_run_id}.py",
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "content": user_code
    })

    result = ""
    # 15s is standard for complex cloud operations
    EXEC_TIMEOUT = 15 

    try:
        if language == 'python':
            # '-u' forces unbuffered output so result is sent immediately
            process = subprocess.run(['python3', '-u', '-c', user_code], capture_output=True, text=True, timeout=EXEC_TIMEOUT)
            result = process.stdout if process.returncode == 0 else process.stderr
            
        elif language == 'java':
            # Isolation to prevent 'Main.class' conflicts in complex runs
            work_dir = f"temp_{unique_run_id}"
            os.makedirs(work_dir, exist_ok=True)
            java_file = os.path.join(work_dir, "Main.java")
            
            full_code = user_code if "public class" in user_code else f"public class Main {{ public static void main(String[] args) {{ {user_code} }} }}"
            with open(java_file, "w") as f: f.write(full_code)
            
            compile_proc = subprocess.run(['javac', java_file], capture_output=True, text=True, timeout=EXEC_TIMEOUT)
            if compile_proc.returncode == 0:
                run_proc = subprocess.run(['java', '-cp', work_dir, 'Main'], capture_output=True, text=True, timeout=EXEC_TIMEOUT)
                result = run_proc.stdout
            else: result = compile_proc.stderr
            
            shutil.rmtree(work_dir, ignore_errors=True) # Cleanup only after Java runs

        elif language == 'javascript':
            process = subprocess.run(['node', '-e', user_code], capture_output=True, text=True, timeout=EXEC_TIMEOUT)
            result = process.stdout if process.returncode == 0 else process.stderr

        elif language == 'JSON':
            try:
                parsed = json.loads(user_code)
                result = json.dumps(parsed, indent=4) # Pretty-print complex JSON
            except: result = "Invalid JSON Structure ❌"

        elif language == 'TypeScript':
            # Requires 'ts-node' or 'tsc' installed in codespace
            with open("temp.ts", "w") as f: f.write(user_code)
            process = subprocess.run(['ts-node', 'temp.ts'], capture_output=True, text=True, timeout=5)
            result = process.stdout if process.returncode == 0 else process.stderr

        elif language == 'MySQL':
            result = ">> SQL Engine Simulation:\n>> Query parsed. Connection to cloud DB required for live results."

        else:
            result = f">> {language} processing finished."

    except subprocess.TimeoutExpired:
        result = "Error: Execution timed out. Complexity too high for cloud environment."
    except Exception as e:
        result = f"System Error: {str(e)}"

    if user_prompt:
        result += f"\n\n[AI Prompt]: {user_prompt}"

    return jsonify({"output": result or "Success.", "id": new_id})
    
@app.route('/delete/<id>', methods=['DELETE'])
def delete_file(id):
    global history_db
    # Filter out the file with the matching ID
    history_db = [f for f in history_db if f['id'] != id]
    return jsonify({"status": "success", "message": f"File {id} deleted."})

# Fetch specific file content for the "Edit" feature
@app.route('/get_file/<id>', methods=['GET'])
def get_file(id):
    file_entry = next((f for f in history_db if f['id'] == id), None)
    if file_entry:
        return jsonify(file_entry)
    return jsonify({"error": "File not found"}), 404

if __name__ == '__main__':
    # Start the server once
    app.run(host='0.0.0.0', port=5000, debug=True)