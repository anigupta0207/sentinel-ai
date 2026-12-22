from agent.lab import Lab, allowed, tools
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace as NS
import tempfile, time, json
def verify(condition):
    if not condition:
        raise AssertionError("Self-test failed")


def self_test(bundle):
    from unittest.mock import patch
    state=dict(Status="exited",ExitCode=42,OOMKilled=False)
    down=["DOWN"]*3
    verify(allowed(state,True,down,False))
    for s,seen,checks,used in [
        (state,False,down,False),(state,True,down,True),(state,True,["UP"]*3,False),
        (state,True,down[:2],False),(dict(state,OOMKilled=True),True,down,False),
        (dict(state,ExitCode=1),True,down,False),(dict(state,Status="running"),True,down,False)]:
        verify(not allowed(s,seen,checks,used))
    tools.dispatch("inspect_container",{},{"inspect_container":lambda:True})
    try:
        tools.dispatch("restart_container",{"id":"external"},{})
    except ValueError:
        pass
    else:
        raise AssertionError("Accepted a tool argument")
    class Fake:
        calls=iter(["restart_container","inspect_container","check_health","restart_container",
                    "check_health","inspect_container","check_health","restart_container","escalate_incident"])
        def embed(self,**kwargs):
            return NS(embeddings=[[1.,2.]])
        def chat(self,**kw):
            if "tools" in kw:
                return NS(message=NS(tool_calls=[NS(function=NS(name=next(self.calls),arguments={}))]))
            return NS(message=NS(content=json.dumps(dict(summary="Test",suspected_cause="Simulation",
                       severity="high",evidence_ids=[1,2],historical_ids=["step11-test"],
                       unknowns=[],recommendation="review_restart",explanation="Test"))))
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        old=root/"reports/step11/test"
        old.mkdir(parents=True)
        (old/"audit.jsonl").write_text('{"event":"probe","status":"DOWN"}\n{"event":"lab_pass"}\n')
        lab=Lab(root,bundle,Fake())
        starts=[]
        def mock_docker(*args):
            if args[0]=="run":
                state["Status"]="running"
                return "abc"
            if args[0]=="inspect":
                return json.dumps([{"Id":"abc","Config":{"Labels":{"sentinel.lab144":lab.run}},"State":state}])
            if args[0]=="kill":
                state["Status"]="exited"
            if args[0]=="start":
                starts.append(args[1])
                state["Status"]="running"
            return "127.0.0.1:12345"
        lab.probe=lambda: ("UP",200,1.) if state["Status"]=="running" else ("DOWN",None,None)
        ticks=iter(range(100))
        def metrics():
            return dict(timestamp=datetime.fromtimestamp(1700000000+next(ticks)*2,timezone.utc).isoformat(),
                        cpu_pct=10,mem_pct=55,disk_pct=60)
        with patch("agent.lab.docker",mock_docker),patch("agent.lab.collect_metrics",metrics),patch.object(time,"sleep",lambda _:None):
            lab.execute()
        verify(starts==["abc"] and lab.outcomes==["recovered","escalated"])
        verify(len(list(lab.path.glob("diagnosis-*.json")))==2)
    print("SELF-TEST PASS | Docker and Ollama simulated | real ML, retrieval ranking and policy")
