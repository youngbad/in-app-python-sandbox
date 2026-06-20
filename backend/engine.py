import os
import sys
import json
import time
import tempfile
import subprocess

def execute_code(code: str, input_data: dict, timeout: int = 5):
    runner_script = f"""
import json
import sys

# Ustawienie limitów pamięci (do 50 MB, zadziała głównie w systemach uniksowych)
try:
    import resource
    def set_limits():
        megabytes = 50 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (megabytes, megabytes))
    set_limits()
except ImportError:
    pass

{code}

if __name__ == '__main__':
    try:
        input_data = json.loads(sys.argv[1])
        result = transform(input_data)
        print(json.dumps({{"success": True, "data": result}}))
    except Exception as e:
        print(json.dumps({{"success": False, "error": str(e)}}))
"""
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
        f.write(runner_script)
        script_path = f.name
        
    start_time = time.time()
    try:
        process = subprocess.run(
            [sys.executable, script_path, json.dumps(input_data)],
            capture_output=True,
            text=True,
            timeout=timeout
        )
        exec_time = time.time() - start_time
        
        stdout_lines = [line for line in process.stdout.strip().split('\n') if line.strip()]
        last_line = stdout_lines[-1] if stdout_lines else ""
        
        # Wyciągamy pozostałe print() robione przez użytkownika
        user_stdout = '\n'.join(stdout_lines[:-1]) if len(stdout_lines) > 1 else ""

        try:
            parsed_output = json.loads(last_line)
            output = parsed_output.get("data") if parsed_output.get("success") else parsed_output.get("error")
        except Exception:
            output = process.stdout
            user_stdout = process.stdout

        return {
            "output": output,
            "execution_time": round(exec_time, 4),
            "stdout": user_stdout,
            "stderr": process.stderr,
            "error": process.stderr if process.returncode != 0 else None
        }
    except subprocess.TimeoutExpired as e:
        exec_time = time.time() - start_time
        return {
            "output": "Execution timed out",
            "execution_time": round(exec_time, 4),
            "stdout": e.stdout.decode('utf-8') if e.stdout else "",
            "stderr": e.stderr.decode('utf-8') if e.stderr else "",
            "error": "Timeout"
        }
    finally:
        if os.path.exists(script_path):
            os.remove(script_path)
