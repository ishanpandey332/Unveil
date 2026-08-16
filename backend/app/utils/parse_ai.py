import json
import re
from typing import Any

def parse_ai_response(raw_text: str) -> Any:
    if not raw_text:
        return None
        
    try:
        first_brace = raw_text.find('{')
        last_brace = raw_text.rfind('}')
        
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            json_content = raw_text[first_brace:last_brace + 1]
            return json.loads(json_content)
            
        cleaned = re.sub(r'```json', '', raw_text)
        cleaned = re.sub(r'```', '', cleaned).strip()
        return json.loads(cleaned)
    except Exception as e:
        print(f"AI response parse error: {str(e)}")
        return None
