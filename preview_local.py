"""Temporary preview. A normal Start.cmd launch can take over this port."""
import threading
from pathlib import Path
import uvicorn
from app import app

def run(port=8766):
    app.title='FaultLab local preview'
    flag=Path(__file__).resolve().parent/'private'/('handover-'+str(port))
    flag.unlink(missing_ok=True)
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port))
    def watch():
        import time
        while not server.should_exit:
            time.sleep(.25)
            if flag.is_file():
                server.should_exit=True
                break
    threading.Thread(target=watch,daemon=True).start()
    server.run()
    flag.unlink(missing_ok=True)
if __name__=='__main__':run()
