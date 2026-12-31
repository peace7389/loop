"""Startup file for the Muse server on GPU 7 only (the operator, 2026-12-31 evening, "way 2"): with a drafter, vLLM 0.36.0 looks the
reasoning parser up by name while loading the drafter, before its engine process has imported --reasoning-parser-plugin, so the plugin's
name 'muse_answer' is unknown there (KeyError). Python imports this file at the start of every process whose PYTHONPATH holds this folder;
start_muse_try.sh sets that, and MUSE_ANSWER_PARSER, only for the Muse server's try "dflashsite". With MUSE_ANSWER_PARSER set, it imports the
plugin the way vLLM itself does (ReasoningParserManager.import_reasoning_parser), so the name is known from the first line on. Nothing is
installed; the shared vLLM environment, Qwen4's server and the harness never see this folder.
It stands in front of Ubuntu's own sitecustomize (/etc/python3.12/sitecustomize.py), so it does that file's one job too (apport's hook)."""
import os

try:
    import apport_python_hook
except ImportError:
    pass
else:
    apport_python_hook.install()

_plugin = os.environ.get("MUSE_ANSWER_PARSER")
if _plugin:
    try:
        from vllm.reasoning import ReasoningParserManager
        ReasoningParserManager.import_reasoning_parser(_plugin)
    except Exception as e:   # never stop a process from starting; the server's own error then shows
        import sys
        print(f"muse_site/sitecustomize: plugin not imported: {e!r}", file=sys.stderr)
