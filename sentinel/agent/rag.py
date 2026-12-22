import json
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field
class Diagnosis(BaseModel):
    model_config = ConfigDict(extra='forbid')
    summary: str
    suspected_cause: str
    severity: Literal['low', 'medium', 'high', 'critical']
    evidence_ids: list[int] = Field(min_length=1)
    unknowns: list[str]
    recommendation: Literal['monitor', 'investigate', 'review_restart', 'escalate']
    explanation: str

def validate(raw, events):
    result = Diagnosis.model_validate_json(raw)
    if not set(result.evidence_ids) <= {e['evidence_id'] for e in events}:
        raise ValueError('Model cited nonexistent evidence')
    return result

class RAGDiagnosis(Diagnosis):
    evidence_ids: list[int] = Field(min_length=1, max_length=8)
    historical_ids: list[str] = Field(default_factory=list, max_length=3)


def check(raw, events, retrieved):
    result = RAGDiagnosis.model_validate_json(raw)
    validate(result.model_dump_json(exclude={'historical_ids'}), events)
    if not set(result.historical_ids) <= {r['id'] for r in retrieved}:
        raise ValueError('Unknown historical reference')
    if len(set(result.evidence_ids)) != len(result.evidence_ids) or len(result.evidence_ids)>8:
        raise ValueError('Use at most eight distinct current evidence IDs')
    return result


def generate(client, model, prompt, payload, events, retrieved):
    messages=[{'role':'system','content':prompt + ' Select only the most relevant failure, recovery and escalation events. Never cite more than eight IDs.'},{'role':'user','content':json.dumps(payload)}]
    schema=RAGDiagnosis.model_json_schema()
    schema['properties']['evidence_ids']['items']['enum']=[e['evidence_id'] for e in events]
    for attempt in range(1,4):
        print(f'Generating diagnosis (attempt {attempt}/3)...',flush=True)
        response=client.chat(model=model,messages=messages,format=schema,options={'temperature':0 if attempt==1 else 0.2,'num_ctx':8192})
        raw=response.message.content or ''
        try:
            return check(raw,events,retrieved)
        except ValueError as exc:
            print(f'Validation rejected attempt {attempt}.',flush=True)
            if attempt==3: raise
            messages=[messages[0],messages[1],{'role':'user','content':'Previous output failed validation. Generate a new complete JSON response. Use 1 to 8 unique current evidence IDs, only supplied historical IDs, and the required schema. Validation feedback: '+str(exc)[:600]}]
