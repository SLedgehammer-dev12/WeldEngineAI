#!/usr/bin/env python3
"""
Graphify - Deterministic Codebase Knowledge Graph & Impact Analyzer for WeldEngineAI (WPS).
Extracts Python AST symbols, import dependencies, function call graphs, FastAPI routes,
SQLite schema tables, JS UI handlers/API calls, and test-to-source mappings locally
without external APIs or third-party dependencies.
"""

import ast
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parents[4]
CACHE_DIR = WORKSPACE_ROOT / ".graphify"
GRAPH_FILE = CACHE_DIR / "graph.json"
REPORT_FILE = CACHE_DIR / "GRAPH_REPORT.md"


class CodebaseGraphBuilder:
    def __init__(self, root_dir: Path):
        self.root_dir = root_dir
        self.nodes: dict = {}
        self.edges: list = []
        self.file_to_symbols: dict = defaultdict(list)
        self.symbol_to_file: dict = {}
        self.call_graph: dict = defaultdict(set)
        self.import_graph: dict = defaultdict(set)
        self.table_usages: dict = defaultdict(set)
        self.test_mappings: dict = defaultdict(set)
        self.routes: list = []
        self.js_api_calls: dict = defaultdict(set)
        self.file_line_counts: dict = {}

    def should_skip(self, path: Path) -> bool:
        parts = path.parts
        skip_dirs = {
            ".git", ".opencode", ".agents", ".pytest_cache", "__pycache__",
            "build", "dist", "node_modules", ".graphify", ".mypy_cache",
            ".ruff_cache", "installer/output", "release", "dmg_stage",
            "bundled_bin", "htmlcov", "uploads", "teardown-out",
        }
        return any(d in parts for d in skip_dirs)

    def scan_files(self):
        for py_path in sorted(self.root_dir.rglob("*.py")):
            if not self.should_skip(py_path):
                self.parse_python_file(py_path)

        static_js_dir = self.root_dir / "static" / "js"
        if static_js_dir.exists():
            for js_path in sorted(static_js_dir.rglob("*.js")):
                if not self.should_skip(js_path) and ".min." not in js_path.name:
                    self.parse_js_file(js_path)

        self._detect_sql_tables()
        self._map_tests_to_sources()

    def parse_python_file(self, file_path: Path):
        rel_path = file_path.relative_to(self.root_dir).as_posix()
        try:
            content = file_path.read_text(encoding="utf-8", errors="replace")
            self.file_line_counts[rel_path] = len(content.splitlines())
            tree = ast.parse(content, filename=rel_path)
        except Exception:
            return

        file_node_id = f"file:{rel_path}"
        self.nodes[file_node_id] = {
            "type": "file",
            "lang": "python",
            "name": rel_path,
            "path": rel_path,
            "lines": self.file_line_counts[rel_path],
        }
        self.file_to_symbols.setdefault(rel_path, [])

        # Detect router prefix in file if any
        prefix_match = re.search(r'APIRouter\([^)]*prefix\s*=\s*["\']([^"\']+)["\']', content)
        router_prefix = prefix_match.group(1) if prefix_match else ""

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.edges.append({
                        "source": file_node_id,
                        "target": f"module:{alias.name}",
                        "relation": "imports",
                    })
                    self.import_graph[rel_path].add(alias.name)
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if node.level:
                    base_parts = list(Path(rel_path).with_suffix("").parts)
                    package_parts = base_parts[:-1]
                    climb = node.level - 1
                    if climb:
                        package_parts = package_parts[:-climb] if climb <= len(package_parts) else []
                    resolved_parts = package_parts + ([module] if module else [])
                    module = ".".join(resolved_parts)
                self.edges.append({
                    "source": file_node_id,
                    "target": f"module:{module}",
                    "relation": "imports_from",
                    "names": [alias.name for alias in node.names if alias.name != "*"],
                })
                self.import_graph[rel_path].add(module)

            elif isinstance(node, ast.ClassDef):
                class_id = f"class:{rel_path}:{node.name}"
                self.nodes[class_id] = {
                    "type": "class",
                    "name": node.name,
                    "path": rel_path,
                    "line": node.lineno,
                }
                self.edges.append({
                    "source": file_node_id,
                    "target": class_id,
                    "relation": "defines_class",
                })
                self.file_to_symbols[rel_path].append(node.name)
                self.symbol_to_file[node.name] = rel_path

            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fn_id = f"function:{rel_path}:{node.name}"
                self.nodes[fn_id] = {
                    "type": "function",
                    "name": node.name,
                    "path": rel_path,
                    "line": node.lineno,
                }
                self.edges.append({
                    "source": file_node_id,
                    "target": fn_id,
                    "relation": "defines_function",
                })
                self.file_to_symbols[rel_path].append(node.name)
                self.symbol_to_file[node.name] = rel_path

                # Detect FastAPI route decorators
                for dec in node.decorator_list:
                    if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute):
                        method = dec.func.attr.lower()
                        if method in {"get", "post", "put", "delete", "patch"} and dec.args:
                            arg0 = dec.args[0]
                            if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                                full_route = f"{router_prefix}{arg0.value}"
                                route_id = f"route:{method.upper()}:{full_route}"
                                self.routes.append({
                                    "method": method.upper(),
                                    "path": full_route,
                                    "handler": node.name,
                                    "file": rel_path,
                                    "line": node.lineno,
                                })
                                self.nodes[route_id] = {
                                    "type": "route",
                                    "name": f"{method.upper()} {full_route}",
                                    "path": rel_path,
                                    "line": node.lineno,
                                }
                                self.edges.append({
                                    "source": fn_id,
                                    "target": route_id,
                                    "relation": "exposes_route",
                                })

                # Call resolution inside function
                for sub_node in ast.walk(node):
                    if isinstance(sub_node, ast.Call):
                        target_name = None
                        if isinstance(sub_node.func, ast.Name):
                            target_name = sub_node.func.id
                        elif isinstance(sub_node.func, ast.Attribute):
                            target_name = sub_node.func.attr
                        if target_name:
                            self.call_graph[target_name].add(f"{rel_path}:{node.name}")
                            self.edges.append({
                                "source": fn_id,
                                "target": f"call:{target_name}",
                                "relation": "calls",
                            })

    def parse_js_file(self, file_path: Path):
        rel_path = file_path.relative_to(self.root_dir).as_posix()
        try:
            content = file_path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return

        lines = content.splitlines()
        self.file_line_counts[rel_path] = len(lines)
        file_node_id = f"file:{rel_path}"
        self.nodes[file_node_id] = {
            "type": "file",
            "lang": "javascript",
            "name": rel_path,
            "path": rel_path,
            "lines": len(lines),
        }
        self.file_to_symbols.setdefault(rel_path, [])

        fn_pattern = re.compile(r"^\s*(?:async\s+)?function\s+([a-zA-Z_$][a-zA-Z0-9_$]*)\s*\(")
        cls_pattern = re.compile(r"^\s*class\s+([a-zA-Z_$][a-zA-Z0-9_$]*)\b")
        api_pattern = re.compile(r'["\'`](/api/[a-zA-Z0-9_/{}/$-]+)["\'`]')

        for lineno, line in enumerate(lines, start=1):
            m_fn = fn_pattern.match(line)
            if m_fn:
                name = m_fn.group(1)
                fn_id = f"function:{rel_path}:{name}"
                self.nodes[fn_id] = {
                    "type": "function",
                    "name": name,
                    "path": rel_path,
                    "line": lineno,
                }
                self.edges.append({
                    "source": file_node_id,
                    "target": fn_id,
                    "relation": "defines_function",
                })
                self.file_to_symbols[rel_path].append(name)
                self.symbol_to_file[name] = rel_path

            m_cls = cls_pattern.match(line)
            if m_cls:
                name = m_cls.group(1)
                cls_id = f"class:{rel_path}:{name}"
                self.nodes[cls_id] = {
                    "type": "class",
                    "name": name,
                    "path": rel_path,
                    "line": lineno,
                }
                self.edges.append({
                    "source": file_node_id,
                    "target": cls_id,
                    "relation": "defines_class",
                })
                self.file_to_symbols[rel_path].append(name)
                self.symbol_to_file[name] = rel_path

            for api_match in api_pattern.findall(line):
                self.js_api_calls[api_match].add(rel_path)
                self.edges.append({
                    "source": file_node_id,
                    "target": f"endpoint:{api_match}",
                    "relation": "calls_api",
                })

    def _detect_sql_tables(self):
        schema_sources = [self.root_dir / "backend" / "database" / "db.py"]
        mig_dir = self.root_dir / "migrations" / "versions"
        if mig_dir.exists():
            schema_sources.extend(sorted(mig_dir.glob("*.py")))

        tables = set()
        table_origin = {}
        for src in schema_sources:
            if not src.exists():
                continue
            rel_src = src.relative_to(self.root_dir).as_posix()
            txt = src.read_text(encoding="utf-8", errors="replace")
            raw_tables = re.findall(
                r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([a-zA-Z0-9_]+)",
                txt,
                re.IGNORECASE,
            )
            for t in raw_tables:
                if t.lower() not in {"if", "not", "exists"}:
                    tables.add(t)
                    table_origin.setdefault(t, rel_src)

        for table in sorted(tables):
            table_id = f"table:{table}"
            self.nodes[table_id] = {
                "type": "db_table",
                "name": table,
                "path": table_origin.get(table, "backend/database/db.py"),
            }

        for rel_path in self.file_to_symbols:
            if rel_path.startswith("backend/"):
                full_p = self.root_dir / rel_path
                if full_p.exists():
                    txt = full_p.read_text(encoding="utf-8", errors="replace")
                    for table in tables:
                        if re.search(r"\b" + re.escape(table) + r"\b", txt, re.IGNORECASE):
                            self.table_usages[table].add(rel_path)
                            self.edges.append({
                                "source": f"file:{rel_path}",
                                "target": f"table:{table}",
                                "relation": "queries_table",
                            })

    def _map_tests_to_sources(self):
        test_files = [f for f in self.file_to_symbols if Path(f).name.startswith("test_")]
        for tf in test_files:
            content = (self.root_dir / tf).read_text(encoding="utf-8", errors="replace")
            for rel_path in self.file_to_symbols:
                if rel_path.startswith("backend/"):
                    mod_name = Path(rel_path).stem
                    mod_import = rel_path.replace("/", ".").replace(".py", "")
                    if mod_name == "__init__":
                        mod_name = Path(rel_path).parent.name
                    if mod_import in content or (len(mod_name) > 3 and re.search(r"\b" + re.escape(mod_name) + r"\b", content)):
                        self.test_mappings[rel_path].add(tf)
                        self.edges.append({
                            "source": f"file:{tf}",
                            "target": f"file:{rel_path}",
                            "relation": "tests",
                        })

    def export_graph(self) -> dict:
        py_files = [n for n in self.nodes.values() if n["type"] == "file" and n.get("lang") == "python"]
        js_files = [n for n in self.nodes.values() if n["type"] == "file" and n.get("lang") == "javascript"]
        return {
            "summary": {
                "total_nodes": len(self.nodes),
                "total_edges": len(self.edges),
                "total_files": len(py_files) + len(js_files),
                "python_files": len(py_files),
                "js_files": len(js_files),
                "total_symbols": len([n for n in self.nodes.values() if n["type"] in ("class", "function")]),
                "total_routes": len(self.routes),
                "total_tables": len([n for n in self.nodes.values() if n["type"] == "db_table"]),
            },
            "nodes": self.nodes,
            "edges": self.edges,
            "routes": self.routes,
            "js_api_calls": {k: sorted(list(v)) for k, v in self.js_api_calls.items()},
            "call_graph": {k: sorted(list(v)) for k, v in self.call_graph.items()},
            "table_usages": {k: sorted(list(v)) for k, v in self.table_usages.items()},
            "test_mappings": {k: sorted(list(v)) for k, v in self.test_mappings.items()},
        }

    def save(self):
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        data = self.export_graph()
        with open(GRAPH_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        self._write_report(data)
        print(
            f"[Graphify] Knowledge graph saved: {GRAPH_FILE} "
            f"({data['summary']['total_nodes']} nodes, {data['summary']['total_edges']} edges, "
            f"{data['summary']['total_routes']} routes)"
        )

    def _write_report(self, data: dict):
        s = data["summary"]
        # Top imported modules (fan-in)
        fan_in = Counter()
        for edge in data["edges"]:
            if edge["relation"] in ("imports", "imports_from"):
                tgt = edge["target"].replace("module:", "")
                if tgt.startswith("backend"):
                    fan_in[tgt] += 1

        largest_files = sorted(
            ((p, lines) for p, lines in self.file_line_counts.items() if not p.startswith("tests/")),
            key=lambda x: x[1],
            reverse=True,
        )[:12]

        lines = [
            "# WeldEngineAI Knowledge Graph Report",
            "",
            "Generated deterministically by `.agents/skills/graphify/scripts/graphify.py`.",
            "",
            "## Summary",
            f"- **Total Nodes:** {s['total_nodes']}",
            f"- **Total Edges:** {s['total_edges']}",
            f"- **Files Indexed:** {s['total_files']} ({s['python_files']} Python, {s['js_files']} JS)",
            f"- **Classes & Functions:** {s['total_symbols']}",
            f"- **FastAPI Routes:** {s['total_routes']}",
            f"- **SQLite Tables:** {s['total_tables']}",
            "",
            "## Top Internal Hubs (Highest Import Fan-In)",
        ]
        for mod, cnt in fan_in.most_common(12):
            lines.append(f"- `{mod}` ({cnt} internal imports)")

        lines.extend(["", "## Largest Source Modules (by Line Count)"])
        for path, ln in largest_files:
            sym_cnt = len(self.file_to_symbols.get(path, []))
            lines.append(f"- `{path}` — {ln} lines, {sym_cnt} symbols")

        lines.extend(["", "## SQLite Database Tables & Consumers"])
        for tbl in sorted(data["table_usages"].keys()):
            consumers = ", ".join(f"`{c}`" for c in data["table_usages"][tbl])
            lines.append(f"- `{tbl}`: {consumers}")

        lines.extend(["", "## FastAPI Route Surface"])
        for r in sorted(data["routes"], key=lambda x: (x["file"], x["line"])):
            lines.append(f"- `{r['method']} {r['path']}` -> `{r['file']}:{r['handler']}` (L{r['line']})")

        REPORT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def load_graph() -> dict:
    if not GRAPH_FILE.exists():
        builder = CodebaseGraphBuilder(WORKSPACE_ROOT)
        builder.scan_files()
        builder.save()
    with open(GRAPH_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def cmd_build():
    builder = CodebaseGraphBuilder(WORKSPACE_ROOT)
    builder.scan_files()
    builder.save()


def cmd_impact(target: str):
    graph = load_graph()
    target_clean = target.strip()
    print(f"\n🔍 [Graphify Impact Analysis] for: '{target_clean}'")
    print("=" * 60)

    matched_file = None
    for _, node in graph["nodes"].items():
        if node["type"] == "file" and (target_clean in node["path"] or target_clean == node["name"]):
            matched_file = node["path"]
            break

    if matched_file:
        print(f"📁 Target File: {matched_file}")
        tests = graph["test_mappings"].get(matched_file, [])
        print(f"\n🧪 Linked Test Suites ({len(tests)} found):")
        if tests:
            for t in tests:
                print(f"  • {t}")
        else:
            print("  ⚠️  No direct test file linked!")

        importers = []
        for edge in graph["edges"]:
            if edge["relation"] in ("imports", "imports_from"):
                tgt = edge["target"].replace("module:", "").replace(".", "/")
                if tgt and (tgt in matched_file or matched_file.startswith(tgt)):
                    importers.append(edge["source"].replace("file:", ""))

        importers = sorted(set(importers))
        print(f"\n🔗 Downstream Consumers / Importers ({len(importers)} files):")
        for imp in importers[:20]:
            print(f"  • {imp}")
        if len(importers) > 20:
            print(f"  ... and {len(importers) - 20} more.")
        return

    callers = graph["call_graph"].get(target_clean, [])
    if callers:
        print(f"⚡ Function/Symbol Callers ({len(callers)} call sites):")
        for c in callers:
            print(f"  • {c}")
    else:
        print(f"ℹ️ No direct callers found for symbol '{target_clean}' in call graph.")

    if target_clean in graph["table_usages"]:
        print(f"\n🗄️ Database Table Usages for '{target_clean}':")
        for u in graph["table_usages"][target_clean]:
            print(f"  • {u}")


def cmd_callers(symbol: str):
    graph = load_graph()
    callers = graph["call_graph"].get(symbol.strip(), [])
    print(f"\n📞 [Graphify Callers] for symbol: '{symbol}'")
    print("=" * 60)
    if callers:
        for c in callers:
            print(f"  • {c}")
    else:
        print(f"No callers found for '{symbol}'.")


def cmd_stats():
    graph = load_graph()
    summary = graph["summary"]
    print("\n📊 [Graphify Codebase Knowledge Graph Statistics]")
    print("=" * 60)
    for k, v in summary.items():
        print(f"  • {k.replace('_', ' ').capitalize()}: {v}")
    print(f"\nIndexed database tables: {len(graph['table_usages'])}")
    for tbl in sorted(graph["table_usages"].keys()):
        print(f"  - {tbl} (used in {len(graph['table_usages'][tbl])} modules)")


def cmd_test_map(mod_name: str):
    graph = load_graph()
    matches = {k: v for k, v in graph["test_mappings"].items() if mod_name in k}
    print(f"\n🧪 [Graphify Test Mapping] for '{mod_name}':")
    print("=" * 60)
    if not matches:
        print(f"No test mapping found for '{mod_name}'.")
    for mod, tests in matches.items():
        print(f"\nSource: {mod}")
        for t in tests:
            print(f"  • {t}")


def main():
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python3 .agents/skills/graphify/scripts/graphify.py build")
        print("  python3 .agents/skills/graphify/scripts/graphify.py impact <symbol_or_filepath>")
        print("  python3 .agents/skills/graphify/scripts/graphify.py callers <symbol>")
        print("  python3 .agents/skills/graphify/scripts/graphify.py stats")
        print("  python3 .agents/skills/graphify/scripts/graphify.py test-map <module_name>")
        sys.exit(1)

    cmd = sys.argv[1].lower()
    if cmd == "build":
        cmd_build()
    elif cmd == "impact" and len(sys.argv) > 2:
        cmd_impact(sys.argv[2])
    elif cmd == "callers" and len(sys.argv) > 2:
        cmd_callers(sys.argv[2])
    elif cmd == "stats":
        cmd_stats()
    elif cmd == "test-map" and len(sys.argv) > 2:
        cmd_test_map(sys.argv[2])
    else:
        print(f"Unknown or incomplete command: {cmd}")
        sys.exit(1)


if __name__ == "__main__":
    main()
