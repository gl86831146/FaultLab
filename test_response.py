from unittest.mock import patch,MagicMock
import routes,json
from fastapi import HTTPException
with patch('routes.key',return_value='mock'),patch('urllib.request.urlopen') as f:
    f.return_value.__enter__.return_value.read.return_value=json.dumps({'choices':[{'message':{'content':'mock [1]'}}]}).encode()
    result=routes.ask('柴油机微弱故障怎么检测','全部','','1')
    assert result['answer']=='mock [1]' and result['hits']
    f.side_effect=TimeoutError()
    try: routes.ask('柴油机微弱故障怎么检测','全部','','1')
    except HTTPException as e: assert e.status_code==502
    else: raise Exception
    print("mock success and timeout OK")
