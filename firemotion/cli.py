"""braise — the CLI-first harness.

The CLI is a thin, scriptable face over the same core as the web UI.
It must work without an LLM: `status`, `doctor`, `test`, `plan`, `render`
are deterministic. The brain is a provider, not a prerequisite.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

VERSION = "0.1.0"

DEFAULT_CONFIG = {
    "llm": {
        "provider": "local",
        "model": None,
        "base_url": None,
        "api_key_env": None,
        "threads": 2,
        "ctx": 8192,
        "port": 8321,
    },
    "server": {"host": "127.0.0.1", "port": 8080},
}

PROVIDERS = {
    "none": "aucun (harness seul)",
    "local": "local (llama.cpp)",
    "openai": "openai-compatible",
}


class ConfigError(Exception):
    """A config file that cannot be read."""


# ---------------------------------------------------------------- config

def config_path(root: Path) -> Path:
    return root / ".braise" / "config.json"


def load_config(root: Path) -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))  # deep copy
    path = config_path(root)
    if path.exists():
        try:
            data = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigError(f"{path}: {exc}") from exc
        for section, values in data.items():
            if isinstance(values, dict):
                cfg.setdefault(section, {}).update(values)
            else:
                cfg[section] = values
    return cfg


def save_config(root: Path, cfg: dict) -> Path:
    path = config_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
    return path


# ---------------------------------------------------------------- helpers

def _root(args) -> Path:
    raw = getattr(args, "root", None)
    return Path(raw).expanduser().resolve() if raw else Path.cwd().resolve()


def _command_name(args) -> str:
    command = getattr(args, "command", "")
    if command == "llm" and getattr(args, "llm_command", None):
        return f"llm {args.llm_command}"
    return command


def _emit(args, data: dict, human: str, ok: bool = True) -> int:
    if getattr(args, "json", False):
        print(json.dumps({"ok": ok, "command": _command_name(args),
                          "data": data}, indent=2, ensure_ascii=False))
    else:
        print(human)
    return 0


def _fail(args, code: str, message: str, status: int = 1) -> int:
    if getattr(args, "json", False):
        print(json.dumps({"ok": False, "command": _command_name(args),
                          "error": {"code": code, "message": message}},
                         indent=2, ensure_ascii=False))
    else:
        print(f"braise: {message}", file=sys.stderr)
    return status


def _fr(value: float | None) -> str:
    if value is None:
        return "?"
    return f"{value:.1f}".replace(".", ",") + " s"


def _tool_version(name: str) -> str | None:
    try:
        result = subprocess.run([name, "-version"], capture_output=True,
                                text=True, timeout=5)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return (result.stdout.splitlines() or [None])[0]


def _duration(path: Path) -> float | None:
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=5)
        return round(float(result.stdout.strip()), 2)
    except (FileNotFoundError, ValueError, subprocess.TimeoutExpired):
        return None


def _has_qsv() -> bool:
    try:
        result = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"],
                                capture_output=True, text=True, timeout=5)
        return "h264_qsv" in result.stdout
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def _brain_up(port: int) -> bool:
    try:
        with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/health", timeout=1) as response:
            return json.loads(response.read()).get("status") == "ok"
    except (urllib.error.URLError, OSError, ValueError):
        return False


def _models(root: Path) -> list[Path]:
    return sorted((root / "models").glob("*.gguf"))


def _model_path(root: Path, cfg: dict) -> Path | None:
    raw = cfg["llm"].get("model")
    if raw:
        path = Path(raw)
        if not path.is_absolute():
            path = root / path
        if path.exists():
            return path
    models = _models(root)
    return models[0] if models else None


def _server_bin(root: Path) -> Path:
    return root / "tools/llama.cpp-master/build/bin/llama-server"


def _project(root: Path, name: str) -> dict | None:
    video = root / "inbox" / f"{name}.mp4"
    if not video.exists():
        return None
    plan_path = root / "plans" / f"{name}.edl.json"
    plan = None
    if plan_path.exists():
        try:
            plan = json.loads(plan_path.read_text())
        except (OSError, json.JSONDecodeError):
            plan = None
    return {
        "name": name,
        "duration_s": _duration(video),
        "transcript": (root / "inbox" / f"{name}.transcript.json").exists(),
        "plan": plan is not None,
        "approved": bool(plan and plan.get("approved")),
        "result_duration_s": plan.get("result_duration") if plan else None,
        "version": plan.get("version") if plan else None,
    }


def _projects(root: Path) -> list[dict]:
    return [p for p in (
        _project(root, video.stem)
        for video in sorted((root / "inbox").glob("*.mp4"))
    ) if p]


def _provider_line(provider: str, brain: bool) -> str:
    label = PROVIDERS.get(provider, provider)
    if provider == "none":
        return f"{label} · désactivé"
    if provider == "local":
        return f"{label} · {'en ligne' if brain else 'arrêté'}"
    return f"{label} · distant"


# ---------------------------------------------------------------- commands

def cmd_status(args) -> int:
    root = _root(args)
    cfg = load_config(root)
    provider = cfg["llm"]["provider"]
    port = cfg["llm"]["port"]
    brain = _brain_up(port)
    model = _model_path(root, cfg)
    projects = _projects(root)
    outbox = sorted(p.name for p in (root / "outbox").glob("*.mp4"))

    data = {
        "version": VERSION,
        "root": str(root),
        "llm": {
            "provider": provider,
            "model": str(model) if model else None,
            "brain": "on" if brain else "off",
            "port": port,
        },
        "ffmpeg": _tool_version("ffmpeg"),
        "projects": projects,
        "outbox": outbox,
        "jobs": [],
        "server": cfg["server"],
    }

    lines = [f"Braise {VERSION} · {root}"]
    lines.append(f"  cerveau   {_provider_line(provider, brain)}"
                 + (f" · {model.name}" if model else ""))
    ffmpeg = data["ffmpeg"]
    lines.append(f"  ffmpeg    {ffmpeg.split()[2] if ffmpeg else 'introuvable'}")
    if not projects:
        lines.append("  projets   aucun")
    else:
        lines.append(f"  projets   {len(projects)}")
        for project in projects:
            bits = [_fr(project["duration_s"]),
                    "transcript ✓" if project["transcript"] else "sans transcript"]
            if project["plan"]:
                state = "✓" if project["approved"] else "brouillon"
                bits.append(f"plan {_fr(project['result_duration_s'])} {state}")
            else:
                bits.append("sans plan")
            lines.append(f"    {project['name']:<14} " + " · ".join(bits))
    lines.append("  sorties   " + (", ".join(outbox) if outbox else "—"))
    return _emit(args, data, "\n".join(lines))


def cmd_doctor(args) -> int:
    root = _root(args)
    checks: list[dict] = []

    def add(name: str, level: str, detail: str) -> None:
        checks.append({"name": name, "level": level, "detail": detail})

    python_ok = sys.version_info >= (3, 10)
    add("python", "ok" if python_ok else "fail", platform.python_version())

    for tool in ("ffmpeg", "ffprobe"):
        version = _tool_version(tool)
        add(tool, "ok" if version else "fail",
            version.split(" version ")[-1] if version else "introuvable")

    has_qsv = _has_qsv()
    add("qsv", "ok" if has_qsv else "warn",
        "h264_qsv" if has_qsv else "indisponible (repli libx264)")

    models = _models(root)
    add("modèle", "ok" if models else "warn",
        ", ".join(p.name for p in models) if models
        else "aucun .gguf dans models/ — le harness peut tourner sans")

    server = _server_bin(root)
    add("llama-server", "ok" if server.exists() else "warn",
        str(server.relative_to(root)) if server.exists()
        else "introuvable — provider local indisponible")

    for folder in ("inbox", "plans", "outbox"):
        path = root / folder
        writable = path.exists() and os.access(path, os.W_OK)
        add(folder, "ok" if writable else "warn",
            "accessible" if writable else "absent ou non inscriptible")

    transcripts = list((root / "inbox").glob("*.transcript.json"))
    add("transcriptions", "ok" if transcripts else "warn",
        f"{len(transcripts)} fichier(s)")

    ok = not any(c["level"] == "fail" for c in checks)
    symbols = {"ok": "✓", "warn": "!", "fail": "✗"}
    lines = ["Braise doctor"]
    for check in checks:
        lines.append(f"  {symbols[check['level']]} {check['name']:<13} "
                     f"{check['detail']}")
    if ok:
        lines.append("  → prêt" if all(c["level"] == "ok" for c in checks)
                     else "  → prêt (avertissements sans blocage)")
    else:
        lines.append("  → prérequis manquants")
    _emit(args, {"ok": ok, "checks": checks}, "\n".join(lines), ok=ok)
    return 0 if ok else 1


def cmd_test(args) -> int:
    root = _root(args)
    commands = [("unités",
                 [sys.executable, "-m", "unittest", "discover", "-s", "tests",
                  "-v"])]
    if not args.quick:
        commands.append(("smoke", [sys.executable, "smoke_test.py"]))

    results = []
    for label, command in commands:
        if not args.json:
            print(f"→ {label}: {' '.join(command)}", flush=True)
        result = subprocess.run(command, cwd=root, text=True,
                                capture_output=args.json)
        entry = {"label": label, "command": " ".join(command),
                 "returncode": result.returncode}
        if args.json:
            entry["stdout"] = (result.stdout or "")[-4000:]
            entry["stderr"] = (result.stderr or "")[-4000:]
        results.append(entry)
        if result.returncode != 0:
            break

    ok = all(entry["returncode"] == 0 for entry in results)
    if args.json:
        _emit(args, {"ok": ok, "results": results}, "", ok=ok)
        return 0 if ok else 1
    print("OK — tout est vert" if ok else "ÉCHEC — voir ci-dessus")
    return 0 if ok else 1


def cmd_version(args) -> int:
    print(f"braise {VERSION}")
    return 0


# ---------------------------------------------------------------- llm

def _llm_list(args) -> int:
    root = _root(args)
    cfg = load_config(root)
    current = cfg["llm"]["provider"]
    model = _model_path(root, cfg)
    server = _server_bin(root)
    base_url = cfg["llm"].get("base_url")

    providers = [
        {"id": "none", "label": PROVIDERS["none"], "available": True,
         "detail": "plan/render/status sans LLM"},
        {"id": "local", "label": PROVIDERS["local"],
         "available": server.exists() and model is not None,
         "detail": model.name if model else "aucun modèle"},
        {"id": "openai", "label": PROVIDERS["openai"],
         "available": bool(base_url),
         "detail": base_url or "base_url non configurée"},
    ]
    data = {"current": current, "model": str(model) if model else None,
            "providers": providers}
    lines = ["fournisseurs"]
    for provider in providers:
        mark = "*" if provider["id"] == current else " "
        state = "disponible" if provider["available"] else "indisponible"
        lines.append(f"  {mark} {provider['id']:<7} {provider['label']} · "
                     f"{provider['detail']} · {state}")
    return _emit(args, data, "\n".join(lines))


def _llm_status(args) -> int:
    root = _root(args)
    cfg = load_config(root)
    provider = cfg["llm"]["provider"]
    port = cfg["llm"]["port"]
    brain = _brain_up(port)
    model = _model_path(root, cfg)
    server = _server_bin(root)
    data = {
        "provider": provider,
        "provider_label": PROVIDERS.get(provider, provider),
        "model": str(model) if model else None,
        "model_bytes": model.stat().st_size if model else None,
        "base_url": cfg["llm"].get("base_url"),
        "brain": "on" if brain else "off",
        "port": port,
        "server_bin": str(server),
        "server_bin_present": server.exists(),
        "config": str(config_path(root)),
    }
    lines = [
        f"fournisseur  {data['provider_label']}",
        f"modèle       {model.name if model else 'aucun'}",
        f"cerveau      {'en ligne' if brain else 'arrêté'} (port {port})",
        f"llama-server {'présent' if server.exists() else 'introuvable'}",
        f"config       {config_path(root)}",
    ]
    return _emit(args, data, "\n".join(lines))


def _llm_use(args) -> int:
    root = _root(args)
    cfg = load_config(root)
    provider = args.provider

    if args.model:
        model = Path(args.model).expanduser()
        if not model.is_absolute():
            model = root / model
        if not model.exists():
            return _fail(args, "no_model", f"modèle introuvable: {model}", 3)
        cfg["llm"]["model"] = (str(model.relative_to(root))
                               if model.is_relative_to(root) else str(model))
    if args.base_url:
        cfg["llm"]["base_url"] = args.base_url
    if args.api_key_env:
        cfg["llm"]["api_key_env"] = args.api_key_env
    if args.port:
        cfg["llm"]["port"] = args.port
    if args.threads:
        cfg["llm"]["threads"] = args.threads
    if args.ctx:
        cfg["llm"]["ctx"] = args.ctx

    if provider == "local":
        model = _model_path(root, cfg)
        if not model:
            return _fail(args, "no_model",
                         "aucun modèle .gguf dans models/ — téléchargez-en un "
                         "ou utilisez `braise llm use none`", 3)
        cfg["llm"]["model"] = (str(model.relative_to(root))
                               if model.is_relative_to(root) else str(model))
    elif provider == "openai" and not cfg["llm"].get("base_url"):
        return _fail(args, "no_base_url",
                     "provider openai: --base-url est requis "
                     "(ex. http://127.0.0.1:11434/v1)", 2)

    cfg["llm"]["provider"] = provider
    path = save_config(root, cfg)
    data = {"provider": provider, "model": cfg["llm"].get("model"),
            "base_url": cfg["llm"].get("base_url"), "config": str(path)}
    lines = [
        f"fournisseur : {PROVIDERS.get(provider, provider)}",
        f"modèle      : {cfg['llm'].get('model') or '—'}",
        f"config      : {path}",
    ]
    return _emit(args, data, "\n".join(lines))


def _llm_start(args) -> int:
    root = _root(args)
    cfg = load_config(root)
    if cfg["llm"]["provider"] != "local":
        return _fail(args, "not_local",
                     "le provider courant n'est pas local — "
                     "`braise llm use local` d'abord", 3)
    model = _model_path(root, cfg)
    if not model:
        return _fail(args, "no_model", "aucun modèle .gguf dans models/", 3)
    server = _server_bin(root)
    if not server.exists():
        return _fail(args, "no_server",
                     f"llama-server introuvable: {server}", 3)

    os.environ["EDITAI_MODEL"] = str(model)
    os.environ["EDITAI_PORT"] = str(cfg["llm"]["port"])
    os.environ["EDITAI_THREADS"] = str(cfg["llm"]["threads"])
    os.environ["EDITAI_CTX"] = str(cfg["llm"]["ctx"])
    sys.path.insert(0, str(root))
    import agent  # imported after the env is set, on purpose

    try:
        agent.ensure_server()
    except SystemExit as exc:
        return int(exc.code or 1)
    print(f"cerveau prêt — {model.name} · port {cfg['llm']['port']}")
    return 0


def _llm_stop(args) -> int:
    root = _root(args)
    sys.path.insert(0, str(root))
    import agent
    stopped = agent.stop_brain()
    print("cerveau arrêté — RAM libérée" if stopped else "aucun cerveau en cours")
    return 0


def _llm_test(args) -> int:
    root = _root(args)
    cfg = load_config(root)
    provider = cfg["llm"]["provider"]

    if provider == "none":
        return _emit(args, {"provider": "none", "reachable": False},
                     "aucun cerveau configuré (provider none)")

    if provider == "local":
        port = cfg["llm"]["port"]
        up = _brain_up(port)
        data = {"provider": "local", "port": port, "reachable": up}
        if not up:
            return _fail(args, "brain_off",
                         f"cerveau local arrêté sur le port {port} — "
                         "`braise llm start`", 3)
        return _emit(args, data, f"cerveau local en ligne (port {port})")

    base_url = (cfg["llm"].get("base_url") or "").rstrip("/")
    if not base_url:
        return _fail(args, "no_base_url", "base_url non configurée", 2)
    key_env = cfg["llm"].get("api_key_env")
    api_key = os.environ.get(key_env) if key_env else None
    request = urllib.request.Request(f"{base_url}/models")
    if api_key:
        request.add_header("Authorization", f"Bearer {api_key}")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            status = response.status
    except (urllib.error.URLError, OSError) as exc:
        return _fail(args, "unreachable", f"{base_url}: {exc}", 3)
    return _emit(args, {"provider": "openai", "base_url": base_url,
                        "status": status},
                 f"endpoint joignable: {base_url} (HTTP {status})")


# ---------------------------------------------------------------- faces

def _env_for(root: Path, cfg: dict, provider: str) -> dict:
    env = os.environ.copy()
    env["BRAISE_NO_BRAIN"] = "1" if provider == "none" else "0"
    if provider == "local":
        model = _model_path(root, cfg)
        if model:
            env["EDITAI_MODEL"] = str(model)
        env["EDITAI_PORT"] = str(cfg["llm"]["port"])
        env["EDITAI_THREADS"] = str(cfg["llm"]["threads"])
        env["EDITAI_CTX"] = str(cfg["llm"]["ctx"])
    return env


def cmd_run(args) -> int:
    root = _root(args)
    cfg = load_config(root)
    provider = "none" if args.no_brain else cfg["llm"]["provider"]
    port = args.port or cfg["server"]["port"]

    if provider == "openai":
        return _fail(args, "not_wired",
                     "provider openai pas encore branché sur agent.py — "
                     "utilisez `--no-brain` pour démarrer le harness seul", 3)
    if not (root / "webui.py").exists():
        return _fail(args, "no_server", f"webui.py introuvable dans {root}", 3)

    env = _env_for(root, cfg, provider)
    print("Braise — harness")
    print(f"  cerveau : {_provider_line(provider, False)}")
    print(f"  URL     : http://127.0.0.1:{port}")
    if provider == "none":
        print("  (mode sans LLM : chat désactivé, fichiers et plans disponibles)")
    print()
    result = subprocess.run(
        [sys.executable, str(root / "webui.py"), str(port)],
        cwd=root, env=env)
    return result.returncode


def cmd_chat(args) -> int:
    root = _root(args)
    cfg = load_config(root)
    provider = cfg["llm"]["provider"]
    if provider == "none":
        return _fail(args, "brain_disabled",
                     "aucun cerveau configuré — `braise llm use local`", 3)
    if provider == "openai":
        return _fail(args, "not_wired",
                     "provider openai pas encore branché sur agent.py", 3)
    if not (root / "agent.py").exists():
        return _fail(args, "no_agent", f"agent.py introuvable dans {root}", 3)

    env = _env_for(root, cfg, provider)
    command = [sys.executable, str(root / "agent.py")]
    if args.demo:
        command.append("--demo")
    return subprocess.run(command, cwd=root, env=env).returncode


# ---------------------------------------------------------------- parser

def _root_parent() -> argparse.ArgumentParser:
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument("--root", metavar="PATH", default=argparse.SUPPRESS,
                        help="racine du projet (défaut : répertoire courant)")
    return parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="braise",
        description="Braise — post-production vidéo locale, CLI-first. "
                    "Le LLM est optionnel.")
    parser.add_argument("--root", metavar="PATH", default=None,
                        help="racine du projet (défaut : répertoire courant)")
    parser.add_argument("--version", action="version",
                        version=f"braise {VERSION}")
    sub = parser.add_subparsers(dest="command", required=True)
    root_parent = _root_parent()

    run = sub.add_parser("run", parents=[root_parent],
                         help="démarrer le harness (API + UI)")
    run.add_argument("--no-brain", action="store_true",
                     help="démarrer sans charger de LLM")
    run.add_argument("--port", type=int, help="port du serveur web")
    run.set_defaults(func=cmd_run)

    status = sub.add_parser("status", parents=[root_parent],
                            help="état du projet, du cerveau et des sorties")
    status.add_argument("--json", action="store_true")
    status.set_defaults(func=cmd_status)

    doctor = sub.add_parser("doctor", parents=[root_parent],
                            help="vérifier les prérequis")
    doctor.add_argument("--json", action="store_true")
    doctor.set_defaults(func=cmd_doctor)

    test = sub.add_parser("test", parents=[root_parent],
                          help="lancer les tests (unités + smoke)")
    test.add_argument("--quick", action="store_true",
                      help="unités seulement, sans FFmpeg")
    test.add_argument("--json", action="store_true")
    test.set_defaults(func=cmd_test)

    version = sub.add_parser("version", parents=[root_parent],
                             help="afficher la version")
    version.set_defaults(func=cmd_version)

    chat = sub.add_parser("chat", parents=[root_parent],
                          help="chat terminal avec le cerveau")
    chat.add_argument("--demo", action="store_true",
                      help="session scriptée de démonstration")
    chat.set_defaults(func=cmd_chat)

    llm = sub.add_parser("llm", parents=[root_parent],
                         help="choisir et piloter le fournisseur de LLM")
    llm_sub = llm.add_subparsers(dest="llm_command", required=True)

    item = llm_sub.add_parser("list", help="lister les fournisseurs")
    item.add_argument("--json", action="store_true")
    item.set_defaults(func=_llm_list)

    item = llm_sub.add_parser("status", help="état du fournisseur courant")
    item.add_argument("--json", action="store_true")
    item.set_defaults(func=_llm_status)

    item = llm_sub.add_parser("use", help="choisir un fournisseur")
    item.add_argument("provider", choices=sorted(PROVIDERS))
    item.add_argument("--model", metavar="PATH")
    item.add_argument("--base-url", metavar="URL")
    item.add_argument("--api-key-env", metavar="VAR")
    item.add_argument("--port", type=int)
    item.add_argument("--threads", type=int)
    item.add_argument("--ctx", type=int)
    item.add_argument("--json", action="store_true")
    item.set_defaults(func=_llm_use)

    item = llm_sub.add_parser("start", help="démarrer le cerveau local")
    item.set_defaults(func=_llm_start)

    item = llm_sub.add_parser("stop", help="arrêter le cerveau local")
    item.set_defaults(func=_llm_stop)

    item = llm_sub.add_parser("test", help="tester la connexion au cerveau")
    item.add_argument("--json", action="store_true")
    item.set_defaults(func=_llm_test)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args) or 0
    except ConfigError as exc:
        print(f"braise: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\ninterrompu.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
