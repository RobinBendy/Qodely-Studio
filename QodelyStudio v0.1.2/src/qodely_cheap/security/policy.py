"""Statische Sicherheitsprüfung (AST), Secret-Redaktion und KI-Ausgabevalidierung.

Wichtiger Sicherheitsgrundsatz:
Eine erfolgreiche Python-Syntaxprüfung (`ast.parse`) ist niemals eine
Sicherheitsgarantie. Jeder generierte Python-Code wird zusätzlich per
AST-Policy auf gefährliche Imports, Builtins, Dunder-Attributzugriffe und
unkontrollierte Dateisystemzugriffe geprüft.
"""

from __future__ import annotations

import ast
from dataclasses import asdict, dataclass
from pathlib import PurePosixPath, PureWindowsPath
import re

from qodely_cheap.common.diagnostics import Diagnostic, DiagnosticSeverity

# Strikt blockierte Module (Prozess-, OS-, Netzwerk-, Deserialisierungs- & Low-Level-Zugriffe)
STRICTLY_BLOCKED_MODULES: frozenset[str] = frozenset(
    {
        "os",
        "posix",
        "nt",
        "subprocess",
        "socket",
        "socketserver",
        "http",
        "urllib",
        "ctypes",
        "shutil",
        "importlib",
        "pickle",
        "_pickle",
        "marshal",
        "multiprocessing",
        "signal",
        "pty",
        "fcntl",
        "resource",
        "termios",
        "tty",
        "mmap",
        "gc",
        "inspect",
        "builtins",
        "__builtin__",
        "code",
        "codeop",
        "runpy",
        "webbrowser",
        "ftplib",
        "smtplib",
        "telnetlib",
        "ssl",
        "xmlrpc",
        "asyncio",
        "concurrent",
        "threading",
        "_thread",
        "sysconfig",
        "site",
        "venv",
        "ensurepip",
        "pip",
        "pkgutil",
        "zipimport",
        "sqlite3",
        "dbm",
        "shelve",
        "tempfile",
        "glob",
        "netrc",
        "getpass",
        "pwd",
        "grp",
        "spwd",
        "crypt",
        "nis",
        "syslog",
        "curses",
        "readline",
        "rlcompleter",
        "pdb",
        "bdb",
        "faulthandler",
        "tracemalloc",
        "atexit",
        "cProfile",
        "profile",
        "timeit",
        "linecache",
        "traceback",
        "codecs",
    }
)

# Gefährliche Builtin-Funktionen (dynamische Ausführung, Introspektion, Reflexion)
BLOCKED_BUILTINS: frozenset[str] = frozenset(
    {
        "eval",
        "exec",
        "compile",
        "__import__",
        "globals",
        "locals",
        "breakpoint",
        "vars",
        "getattr",
        "setattr",
        "delattr",
        "memoryview",
    }
)

# Gefährliche Dunder-Bezeichner auf Namensebene
BLOCKED_DUNDER_NAMES: frozenset[str] = frozenset(
    {
        "__builtins__",
        "__loader__",
        "__spec__",
        "__file__",
        "__import__",
        "__package__",
        "__cached__",
    }
)

# Gefährliche Dunder- und Frame-Attribute (Sandbox-Escape-Vektoren)
BLOCKED_DUNDER_ATTRS: frozenset[str] = frozenset(
    {
        "__subclasses__",
        "__builtins__",
        "__globals__",
        "__code__",
        "__import__",
        "__class__",
        "__bases__",
        "__base__",
        "__mro__",
        "__dict__",
        "__closure__",
        "__func__",
        "__self__",
        "__loader__",
        "__spec__",
        "__getattribute__",
        "__setattr__",
        "__delattr__",
        "__reduce__",
        "__reduce_ex__",
        "__getstate__",
        "__setstate__",
        "__init_subclass__",
        "__subclasshook__",
        "__wrapped__",
        "__traceback__",
        "tb_frame",
        "f_globals",
        "f_locals",
        "f_builtins",
        "f_back",
        "f_code",
        "gi_frame",
        "gi_code",
        "cr_frame",
        "cr_code",
        "ag_frame",
        "ag_code",
    }
)

# Sensible sys-Attribute, die auch bei allow_sys=True blockiert bleiben
BLOCKED_SYS_ATTRS: frozenset[str] = frozenset(
    {
        "modules",
        "_getframe",
        "_current_frames",
        "settrace",
        "setprofile",
        "addaudithook",
        "meta_path",
        "path_hooks",
        "path_importer_cache",
        "executable",
        "orig_argv",
        "__stdin__",
        "__stdout__",
        "__stderr__",
    }
)

# pathlib.Path-Dateisystem- und Metadatenmethoden (Schreiben, Löschen, Lesen, Sondieren),
# die bei allow_file_ops=False blockiert werden
PATH_BLOCKED_METHODS: frozenset[str] = frozenset(
    {
        "write_text",
        "write_bytes",
        "unlink",
        "rmdir",
        "mkdir",
        "touch",
        "symlink_to",
        "hardlink_to",
        "chmod",
        "lchmod",
        "read_text",
        "read_bytes",
        "iterdir",
        "rglob",
        "exists",
        "is_file",
        "is_dir",
        "is_symlink",
        "is_mount",
        "is_socket",
        "is_fifo",
        "is_block_device",
        "is_char_device",
        "is_junction",
        "stat",
        "lstat",
        "resolve",
        "expanduser",
        "cwd",
        "home",
        "samefile",
        "owner",
        "readlink",
        "absolute",
    }
)

# Methoden, die bei Path-Empfängern (z. B. Path(...).rename/replace/open/group/walk) blockiert werden
PATH_CONTEXTUAL_METHODS: frozenset[str] = frozenset(
    {
        "rename",
        "replace",
        "open",
        "glob",
        "group",
        "walk",
    }
)

PATH_CONSTRUCTOR_NAMES: frozenset[str] = frozenset(
    {
        "Path",
        "PosixPath",
        "WindowsPath",
    }
)

# Muster für Secret-Redaktion in Logs, Tracebacks und Fehlermeldungen
_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    # HTTP Authorization Header: Bearer & Basic Tokens
    (re.compile(r"(?i)\b(Bearer\s+)[A-Za-z0-9._\-+/=]{4,}"), r"\1[REDACTED]"),
    (re.compile(r"(?i)\b(Basic\s+)[A-Za-z0-9+/=]{6,}"), r"\1[REDACTED]"),
    # OpenAI / Anthropic / Stripe ähnliche API-Keys (sk-...)
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{4,}\b"), "[REDACTED_API_KEY]"),
    # Google API Keys
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}\b"), "[REDACTED_API_KEY]"),
    # GitHub Personal Access Tokens
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}\b"), "[REDACTED_TOKEN]"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "[REDACTED_TOKEN]"),
    # AWS Access Key IDs
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    # Slack Tokens
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b"), "[REDACTED_TOKEN]"),
    # Generische Schlüssel-Wert-Paare (api_key=..., secret_key: ..., token=...)
    (
        re.compile(
            r"(?i)\b(api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token|"
            r"refresh[_-]?token|client[_-]?secret|private[_-]?key|password|passwd)\b"
            r"(\s*[:=]\s*)(['\"]?)([^'\"\s,;}{]{4,})\3"
        ),
        r"\1\2\3[REDACTED]\3",
    ),
)

# Muster für unerlaubte Steuerzeichen (außer \n, \r, \t)
_DISALLOWED_CONTROL_CHARS_RE = re.compile(r"[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]")

# Muster zum Ausblenden von Qodely-N-Literalen (N"..." / n"...") und Kommentaren vor Bypass-Prüfung
_QODELY_STRING_OR_COMMENT_RE = re.compile(r'[Nn]"(?:[^"\\]|\\.)*"|#[^\n]*')

# Direkte Python-/JavaScript-/Java-Bypass-Muster in roher KI-Ausgabe (außerhalb von N"..." und Kommentaren)
_AI_BYPASS_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"(?:^|[;\n])\s*import\s+[A-Za-z_][\w.]*"),
        "Direkte 'import'-Anweisung erkannt (Bypass statt Qodely-Syntax).",
    ),
    (
        re.compile(r"(?:^|[;\n])\s*from\s+[A-Za-z_][\w.]*\s+import\b"),
        "Direkte Python-'from ... import'-Anweisung erkannt (Bypass statt Qodely-Syntax).",
    ),
    (
        re.compile(r"(?:^|[;\n])\s*(?:async\s+)?def\s+[A-Za-z_]\w*\s*\("),
        "Direkte Python-'def'-Funktionsdefinition erkannt (Bypass statt Qodely-Syntax).",
    ),
    (
        re.compile(r"(?:^|[;\n])\s*class\s+[A-Za-z_]\w*\s*[\(:{]"),
        "Direkte 'class'-Definition erkannt (Bypass statt Qodely-Syntax).",
    ),
    (
        re.compile(r"(?:^|[;\n])\s*(?:async\s+)?function\s+[A-Za-z_$][\w$]*\s*\("),
        "Direkte JavaScript-'function'-Definition erkannt (Bypass statt Qodely-Syntax).",
    ),
    (
        re.compile(r"(?:^|[;\n])\s*(?:const|let|var)\s+[A-Za-z_$][\w$]*\s*="),
        "Direkte JavaScript-/Java-Variablendeklaration erkannt (Bypass statt Qodely-Syntax).",
    ),
    (
        re.compile(r"\bconsole\.(?:log|error|warn|debug|info)\s*\("),
        "Direkter JavaScript-'console.*'-Aufruf erkannt (Bypass statt Qodely-Syntax).",
    ),
    (
        re.compile(r"\brequire\s*\("),
        "Verbotener direkter JavaScript-'require()'-Aufruf erkannt.",
    ),
    (
        re.compile(r"(?:^|[;\n])\s*(?:public|private|protected)\s+(?:static\s+)?(?:final\s+)?(?:class|interface|enum|void)\b"),
        "Direkte Java-Klassendeklaration/-Methode erkannt (Bypass statt Qodely-Syntax).",
    ),
    (
        re.compile(r"\bSystem\.(?:out|err)\.print(?:ln|f)?\s*\("),
        "Direkter Java-'System.out/err'-Aufruf erkannt (Bypass statt Qodely-Syntax).",
    ),
    (
        re.compile(r"\b(?:Runtime\.getRuntime\s*\(|new\s+ProcessBuilder\b)"),
        "Verbotener direkter Java-Prozesszugriff erkannt.",
    ),
    (
        re.compile(r"\b(?:eval|exec|compile|__import__|globals|locals|breakpoint)\s*\("),
        "Verbotener direkter Builtin-Aufruf erkannt.",
    ),
    (
        re.compile(r"\b(?:os\.system|os\.popen|subprocess\.[A-Za-z_]+)\b"),
        "Verbotener direkter System-/Subprozess-Zugriff erkannt.",
    ),
    (
        re.compile(
            r"\b(?:__subclasses__|__builtins__|__globals__|__code__|__mro__|__bases__)\b"
        ),
        "Verbotener Python-Dunder-Zugriff erkannt.",
    ),
)


@dataclass(frozen=True, slots=True)
class SecurityFinding:
    """Strukturierter Sicherheitsbefund aus der statischen Code-Prüfung."""

    code: str
    severity: DiagnosticSeverity
    message: str
    line: int | None = None

    def to_dict(self) -> dict[str, object]:
        """Serialisiert den Sicherheitsbefund als JSON-fähiges Dictionary."""
        return asdict(self)

    def to_diagnostic(self) -> Diagnostic:
        """Konvertiert den Befund in eine einheitliche `Diagnostic`-Instanz."""
        return Diagnostic(
            code=self.code,
            severity=self.severity,
            message=self.message,
            line=self.line if self.line is not None and self.line > 0 else 1,
            column=1,
        )


@dataclass(slots=True)
class SecurityAuditResult:
    """Gesamtergebnis eines Sicherheits-Audits für Python-Code."""

    safe: bool
    findings: list[SecurityFinding]

    def to_dict(self) -> dict[str, object]:
        """Serialisiert das Audit-Ergebnis inkl. aller Befunde."""
        return {
            "safe": self.safe,
            "findings": [finding.to_dict() for finding in self.findings],
        }

    def to_diagnostics(self) -> list[Diagnostic]:
        """Konvertiert alle Befunde in einheitliche `Diagnostic`-Objekte."""
        return [finding.to_diagnostic() for finding in self.findings]


def _is_unsafe_sandbox_path_literal(raw_path: str) -> bool:
    """Prüft, ob ein statisches Pfadliteral aus dem Sandbox-Verzeichnis ausbricht."""
    stripped = raw_path.strip()
    if not stripped:
        return True
    if stripped.startswith(("~", "/", "\\")):
        return True
    if PurePosixPath(stripped).is_absolute() or PureWindowsPath(stripped).is_absolute():
        return True
    normalized = stripped.replace("\\", "/")
    parts = [part for part in normalized.split("/") if part]
    if ".." in parts:
        return True
    # Windows-Laufwerkspräfix wie "C:foo"
    if len(stripped) >= 2 and stripped[1] == ":" and stripped[0].isalpha():
        return True
    return False


class _PythonSecurityVisitor(ast.NodeVisitor):
    """AST-Visitor zur Durchsetzung der Qodely-Cheap-Sicherheitsrichtlinie."""

    def __init__(self, *, allow_file_ops: bool, allow_sys: bool) -> None:
        self.allow_file_ops = allow_file_ops
        self.allow_sys = allow_sys
        self.findings: list[SecurityFinding] = []
        self._sys_aliases: set[str] = set()
        self._io_aliases: set[str] = set()
        self._io_open_aliases: set[str] = set()
        self._pathlib_aliases: set[str] = set()
        self._path_ctor_aliases: set[str] = set(PATH_CONSTRUCTOR_NAMES)
        self._path_vars: set[str] = set()
        self._reported_call_names: set[int] = set()

    def _add_finding(
        self,
        code: str,
        severity: DiagnosticSeverity,
        message: str,
        node: ast.AST | None = None,
    ) -> None:
        line = getattr(node, "lineno", None) if node is not None else None
        self.findings.append(
            SecurityFinding(code=code, severity=severity, message=message, line=line)
        )

    def _check_module_name(self, module_name: str, node: ast.AST) -> None:
        root = module_name.split(".")[0]
        if root == "sys":
            if self.allow_sys:
                self._add_finding(
                    "SEC012",
                    "warning",
                    "Eingeschränkter Import von 'sys' erkannt; sensible Attribute bleiben blockiert.",
                    node,
                )
            else:
                self._add_finding(
                    "SEC011",
                    "error",
                    "Import von 'sys' ist durch die Sicherheitsrichtlinie blockiert.",
                    node,
                )
            return

        if root in STRICTLY_BLOCKED_MODULES:
            self._add_finding(
                "SEC010",
                "error",
                f"Import des gefährlichen Moduls '{module_name}' ist strikt blockiert.",
                node,
            )

    def _is_path_expression(self, expr: ast.AST) -> bool:
        """Heuristik, ob ein Ausdruck eine `pathlib.Path`-Instanz erzeugt oder hält."""
        if isinstance(expr, ast.Name):
            return expr.id in self._path_vars
        if isinstance(expr, ast.Call):
            if isinstance(expr.func, ast.Name) and expr.func.id in self._path_ctor_aliases:
                return True
            if (
                isinstance(expr.func, ast.Attribute)
                and isinstance(expr.func.value, ast.Name)
                and expr.func.value.id in self._pathlib_aliases
                and expr.func.attr in PATH_CONSTRUCTOR_NAMES
            ):
                return True
            if isinstance(expr.func, ast.Attribute) and self._is_path_expression(expr.func.value):
                return True
        if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Div):
            return self._is_path_expression(expr.left)
        return False

    def _check_path_literal_arg(self, arg: ast.AST, node: ast.AST) -> None:
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            if _is_unsafe_sandbox_path_literal(arg.value):
                self._add_finding(
                    "SEC041",
                    "error",
                    f"Dateipfad '{arg.value}' liegt außerhalb des erlaubten Sandbox-Temp-Verzeichnisses.",
                    node,
                )

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self._check_module_name(alias.name, node)
            bound = alias.asname or alias.name.split(".")[0]
            root = alias.name.split(".")[0]
            if root == "sys":
                self._sys_aliases.add(bound)
            elif root == "io":
                self._io_aliases.add(bound)
            elif root == "pathlib":
                self._pathlib_aliases.add(bound)
                if not self.allow_file_ops:
                    self._add_finding(
                        "SEC040",
                        "error",
                        "Import von 'pathlib' ist bei allow_file_ops=False blockiert.",
                        node,
                    )
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.level > 0:
            self._add_finding(
                "SEC013",
                "error",
                "Relative Imports sind aus Sicherheitsgründen blockiert.",
                node,
            )
            return

        module_name = node.module or ""
        self._check_module_name(module_name, node)
        root = module_name.split(".")[0]

        for alias in node.names:
            bound = alias.asname or alias.name
            if root == "sys" and alias.name in BLOCKED_SYS_ATTRS:
                self._add_finding(
                    "SEC014",
                    "error",
                    f"Import des geschützten 'sys'-Attributs '{alias.name}' ist blockiert.",
                    node,
                )
            elif root == "io":
                if alias.name == "open_code":
                    self._add_finding(
                        "SEC020",
                        "error",
                        "Import von 'io.open_code' ist strikt blockiert.",
                        node,
                    )
                elif alias.name in {"open", "FileIO"}:
                    self._io_open_aliases.add(bound)
                    if not self.allow_file_ops:
                        self._add_finding(
                            "SEC040",
                            "error",
                            f"Dateisystem-Import 'io.{alias.name}' ist bei allow_file_ops=False blockiert.",
                            node,
                        )
            elif root == "pathlib":
                if alias.name in PATH_CONSTRUCTOR_NAMES:
                    self._path_ctor_aliases.add(bound)
                if not self.allow_file_ops:
                    self._add_finding(
                        "SEC040",
                        "error",
                        f"Dateisystem-Import 'pathlib.{alias.name}' ist bei allow_file_ops=False blockiert.",
                        node,
                    )

        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        if self._is_path_expression(node.value):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    self._path_vars.add(target.id)
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if node.value is not None and self._is_path_expression(node.value):
            if isinstance(node.target, ast.Name):
                self._path_vars.add(node.target.id)
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        func = node.func

        if isinstance(func, ast.Name):
            name = func.id
            if name in BLOCKED_BUILTINS:
                self._reported_call_names.add(id(func))
                self._add_finding(
                    "SEC020",
                    "error",
                    f"Aufruf des gefährlichen Builtins '{name}()' ist blockiert.",
                    node,
                )
            elif name == "type" and len(node.args) >= 3:
                self._add_finding(
                    "SEC021",
                    "error",
                    "Dynamische Klassenerzeugung mit 3-Argument-'type()' ist blockiert.",
                    node,
                )
            elif name == "open" or name in self._io_open_aliases:
                self._reported_call_names.add(id(func))
                if not self.allow_file_ops:
                    self._add_finding(
                        "SEC040",
                        "error",
                        f"Dateizugriff über '{name}()' ist bei allow_file_ops=False blockiert.",
                        node,
                    )
                else:
                    if node.args:
                        self._check_path_literal_arg(node.args[0], node)
                    for kw in node.keywords:
                        if kw.arg == "file":
                            self._check_path_literal_arg(kw.value, node)
            elif name in self._path_ctor_aliases:
                if not self.allow_file_ops:
                    self._add_finding(
                        "SEC040",
                        "error",
                        f"Dateisystem-Konstruktor '{name}()' ist bei allow_file_ops=False blockiert.",
                        node,
                    )
                else:
                    for arg in node.args:
                        self._check_path_literal_arg(arg, node)

        elif isinstance(func, ast.Attribute):
            attr = func.attr
            # io.open / io.FileIO / io.open_code
            if isinstance(func.value, ast.Name) and func.value.id in self._io_aliases:
                if attr == "open_code":
                    self._add_finding(
                        "SEC020",
                        "error",
                        "Aufruf von 'io.open_code()' ist strikt blockiert.",
                        node,
                    )
                elif attr in {"open", "FileIO"}:
                    if not self.allow_file_ops:
                        self._add_finding(
                            "SEC040",
                            "error",
                            f"Dateizugriff über 'io.{attr}()' ist bei allow_file_ops=False blockiert.",
                            node,
                        )
                    elif node.args:
                        self._check_path_literal_arg(node.args[0], node)

            # pathlib.Path(...) Konstruktor über Modul-Alias
            if (
                isinstance(func.value, ast.Name)
                and func.value.id in self._pathlib_aliases
                and attr in PATH_CONSTRUCTOR_NAMES
            ):
                if not self.allow_file_ops:
                    self._add_finding(
                        "SEC040",
                        "error",
                        f"Dateisystem-Konstruktor 'pathlib.{attr}()' ist bei allow_file_ops=False blockiert.",
                        node,
                    )
                else:
                    for arg in node.args:
                        self._check_path_literal_arg(arg, node)

            # pathlib.Path Schreib-, Lösch-, Lese- und Metadatenmethoden
            if attr in PATH_BLOCKED_METHODS:
                if not self.allow_file_ops:
                    self._add_finding(
                        "SEC042",
                        "error",
                        f"Dateisystem-/Metadatenmethode '.{attr}()' ist bei allow_file_ops=False blockiert.",
                        node,
                    )
                elif attr in {"symlink_to", "hardlink_to"}:
                    self._add_finding(
                        "SEC043",
                        "error",
                        f"Symlink-/Hardlink-Methode '.{attr}()' ist in der Sandbox blockiert.",
                        node,
                    )
                elif attr in {"home", "expanduser"}:
                    self._add_finding(
                        "SEC041",
                        "error",
                        f"Host-Pfadmethode '.{attr}()' ist in der Sandbox blockiert.",
                        node,
                    )
                elif attr == "samefile" and node.args:
                    self._check_path_literal_arg(node.args[0], node)
            elif attr in PATH_CONTEXTUAL_METHODS and self._is_path_expression(func.value):
                if not self.allow_file_ops:
                    self._add_finding(
                        "SEC042",
                        "error",
                        f"Path-Dateisystemmethode '.{attr}()' ist bei allow_file_ops=False blockiert.",
                        node,
                    )
                elif attr in {"rename", "replace"} and node.args:
                    self._check_path_literal_arg(node.args[0], node)

        self.generic_visit(node)

    def visit_BinOp(self, node: ast.BinOp) -> None:
        if (
            self.allow_file_ops
            and isinstance(node.op, ast.Div)
            and self._is_path_expression(node.left)
        ):
            self._check_path_literal_arg(node.right, node)
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if id(node) in self._reported_call_names:
            return
        if isinstance(node.ctx, ast.Load):
            if node.id in BLOCKED_BUILTINS:
                self._add_finding(
                    "SEC020",
                    "error",
                    f"Referenz auf gefährliches Builtin '{node.id}' ist blockiert.",
                    node,
                )
            elif node.id in BLOCKED_DUNDER_NAMES:
                self._add_finding(
                    "SEC030",
                    "error",
                    f"Zugriff auf geschützten Dunder-Bezeichner '{node.id}' ist blockiert.",
                    node,
                )
            elif node.id == "open" and not self.allow_file_ops:
                self._add_finding(
                    "SEC040",
                    "error",
                    "Referenz auf 'open' ist bei allow_file_ops=False blockiert.",
                    node,
                )
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in BLOCKED_DUNDER_ATTRS:
            self._add_finding(
                "SEC031",
                "error",
                f"Zugriff auf gefährliches Dunder-/Frame-Attribut '.{node.attr}' ist blockiert.",
                node,
            )
        elif (
            isinstance(node.value, ast.Name)
            and node.value.id in self._sys_aliases
            and node.attr in BLOCKED_SYS_ATTRS
        ):
            self._add_finding(
                "SEC014",
                "error",
                f"Zugriff auf geschütztes 'sys'-Attribut '.{node.attr}' ist blockiert.",
                node,
            )
        elif node.attr in {"addaudithook", "_getframe", "_current_frames", "settrace", "setprofile"}:
            self._add_finding(
                "SEC014",
                "error",
                f"Zugriff auf kritisches Laufzeit-Attribut '.{node.attr}' ist blockiert.",
                node,
            )
        self.generic_visit(node)


def audit_python_code(
    python_code: str,
    *,
    allow_file_ops: bool = False,
    allow_sys: bool = False,
) -> SecurityAuditResult:
    """Analysiert Python-Code statisch per AST gegen die Sicherheitsrichtlinie.

    Hinweis: Eine erfolgreiche Syntaxprüfung stellt niemals eine
    Sicherheitsgarantie dar. Erst ein fehlerfreier AST-Sicherheitsaudit
    erlaubt die Weitergabe an die Sandbox.
    """
    if "\x00" in python_code:
        return SecurityAuditResult(
            safe=False,
            findings=[
                SecurityFinding(
                    code="SEC000",
                    severity="error",
                    message="Python-Code enthält unzulässige Null-Bytes.",
                    line=1,
                )
            ],
        )

    try:
        tree = ast.parse(python_code, mode="exec")
    except SyntaxError as exc:
        return SecurityAuditResult(
            safe=False,
            findings=[
                SecurityFinding(
                    code="SEC001",
                    severity="error",
                    message=f"Ungültige Python-Syntax verhindert die Sicherheitsprüfung: {exc.msg}",
                    line=exc.lineno,
                )
            ],
        )

    visitor = _PythonSecurityVisitor(allow_file_ops=allow_file_ops, allow_sys=allow_sys)
    visitor.visit(tree)

    has_error = any(finding.severity == "error" for finding in visitor.findings)
    return SecurityAuditResult(safe=not has_error, findings=visitor.findings)


def _scrub_c_like_code(code: str, *, allow_backtick: bool = False) -> str:
    """Blendet C-/JS-/Java-Kommentare und String-Literale zeilenerhaltend aus.

    Bei JavaScript-Template-Strings (`...${expr}...`) bleiben `${...}`-Ausdrücke
    bewusst erhalten, damit injizierte Ausdrücke in Template-Strings weiterhin
    vom Sicherheits-Audit erkannt werden.
    """
    out: list[str] = []
    n = len(code)
    i = 0
    template_brace_depth: list[int] = []

    while i < n:
        ch = code[i]
        nxt = code[i + 1] if i + 1 < n else ""

        # Zeilenkommentar // ...
        if ch == "/" and nxt == "/":
            out.append("  ")
            i += 2
            while i < n and code[i] != "\n":
                out.append(" ")
                i += 1
            continue

        # Blockkommentar /* ... */
        if ch == "/" and nxt == "*":
            out.append("  ")
            i += 2
            while i < n:
                if code[i] == "*" and i + 1 < n and code[i + 1] == "/":
                    out.append("  ")
                    i += 2
                    break
                out.append("\n" if code[i] == "\n" else " ")
                i += 1
            continue

        # Java Textblock """ ... """
        if not allow_backtick and ch == '"' and code[i : i + 3] == '"""':
            out.append("   ")
            i += 3
            while i < n:
                if code[i : i + 3] == '"""':
                    out.append("   ")
                    i += 3
                    break
                if code[i] == "\\" and i + 1 < n:
                    out.append(" " if code[i + 1] != "\n" else " \n")
                    i += 2
                    continue
                out.append("\n" if code[i] == "\n" else " ")
                i += 1
            continue

        # Einfache / doppelte String-Literale
        if ch in ('"', "'"):
            quote = ch
            out.append(" ")
            i += 1
            while i < n:
                c = code[i]
                if c == "\\" and i + 1 < n:
                    out.append(" ")
                    out.append("\n" if code[i + 1] == "\n" else " ")
                    i += 2
                    continue
                if c == quote:
                    out.append(" ")
                    i += 1
                    break
                out.append("\n" if c == "\n" else " ")
                i += 1
            continue

        # JS Template-Literal `...` (bewahrt ${...} Ausdrücke!)
        if allow_backtick and ch == "`":
            out.append(" ")
            i += 1
            while i < n:
                c = code[i]
                if c == "\\" and i + 1 < n:
                    out.append(" ")
                    out.append("\n" if code[i + 1] == "\n" else " ")
                    i += 2
                    continue
                if c == "$" and i + 1 < n and code[i + 1] == "{":
                    out.append(" (")
                    i += 2
                    template_brace_depth.append(1)
                    break
                if c == "`":
                    out.append(" ")
                    i += 1
                    break
                out.append("\n" if c == "\n" else " ")
                i += 1
            continue

        if allow_backtick and template_brace_depth:
            if ch == "{":
                template_brace_depth[-1] += 1
                out.append(ch)
                i += 1
                continue
            if ch == "}":
                template_brace_depth[-1] -= 1
                if template_brace_depth[-1] == 0:
                    template_brace_depth.pop()
                    out.append(") ")
                    i += 1
                    # Weiter im Template-Literal bis zum schließenden Backtick oder nächsten ${
                    while i < n:
                        c = code[i]
                        if c == "\\" and i + 1 < n:
                            out.append(" ")
                            out.append("\n" if code[i + 1] == "\n" else " ")
                            i += 2
                            continue
                        if c == "$" and i + 1 < n and code[i + 1] == "{":
                            out.append(" (")
                            i += 2
                            template_brace_depth.append(1)
                            break
                        if c == "`":
                            out.append(" ")
                            i += 1
                            break
                        out.append("\n" if c == "\n" else " ")
                        i += 1
                    continue
                out.append(ch)
                i += 1
                continue

        out.append(ch)
        i += 1

    return "".join(out)


def _line_of_offset(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


# Statische JavaScript-Sicherheitsregeln (Node.js-Sandbox)
_JS_ALWAYS_BLOCKED_RULES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "SEC110",
        re.compile(r"\brequire\s*\("),
        "Aufruf von 'require()' ist in der JavaScript-Sandbox blockiert.",
    ),
    (
        "SEC111",
        re.compile(r"(?:^|[;\n])\s*import\s+(?:[\w*{}\s,]+\s+from\s+|['\"`])"),
        "Statische 'import'-Anweisungen sind in der JavaScript-Sandbox blockiert.",
    ),
    (
        "SEC111",
        re.compile(r"\bimport\s*\("),
        "Dynamische 'import()'-Aufrufe sind in der JavaScript-Sandbox blockiert.",
    ),
    (
        "SEC112",
        re.compile(r"\bprocess\b"),
        "Zugriff auf das Node.js-'process'-Objekt ist in der JavaScript-Sandbox blockiert.",
    ),
    (
        "SEC113",
        re.compile(r"\b(?:child_process|worker_threads|cluster|inspector|dgram|net|tls|http2|https|http|dns|vm|v8|os|perf_hooks|readline)\b"),
        "Zugriff auf systemnahe/Netzwerk-Node-Module ist in der JavaScript-Sandbox blockiert.",
    ),
    (
        "SEC120",
        re.compile(r"\beval\s*\("),
        "Aufruf von 'eval()' ist in der JavaScript-Sandbox strikt blockiert.",
    ),
    (
        "SEC121",
        re.compile(r"\b(?:new\s+)?Function\s*\("),
        "Dynamische Code-Erzeugung über 'Function()' ist in der JavaScript-Sandbox blockiert.",
    ),
    (
        "SEC122",
        re.compile(r"\b(?:__proto__|setPrototypeOf|defineProperty)\b|\.\s*constructor\s*\.\s*constructor\b|\[\s*\.\s*constructor"),
        "Prototype-/Constructor-Manipulation ist in der JavaScript-Sandbox blockiert.",
    ),
    (
        "SEC123",
        re.compile(r"\b(?:globalThis|global|Reflect|Proxy)\b"),
        "Zugriff auf 'globalThis', 'global', 'Reflect' oder 'Proxy' ist in der JavaScript-Sandbox blockiert.",
    ),
    (
        "SEC130",
        re.compile(r"\b(?:fetch|XMLHttpRequest|WebSocket|EventSource|Worker|SharedWorker|importScripts)\b"),
        "Netzwerk- und Worker-APIs sind in der JavaScript-Sandbox blockiert.",
    ),
)

_JS_FILE_OP_RULES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "SEC140",
        re.compile(
            r"\b(?:fs|readFile|readFileSync|writeFile|writeFileSync|appendFile|appendFileSync|"
            r"unlinkSync|rmSync|rmdirSync|mkdirSync|readdirSync|openSync|createReadStream|createWriteStream)\b"
        ),
        "Dateisystemzugriffe sind in der JavaScript-Sandbox bei allow_file_ops=False blockiert.",
    ),
)

_JS_RAW_DANGEROUS_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "SEC111",
        re.compile(r"(?:^|[;\n])\s*import\s+(?:[\w*{}\s,]+\s+from\s+)?['\"`](?:node:)?[^'\"`]+['\"`]"),
        "Statische 'import'-Anweisungen sind in der JavaScript-Sandbox blockiert.",
    ),
    (
        "SEC122",
        re.compile(r"\[\s*['\"`]constructor['\"`]\s*\]"),
        "Indirekter Constructor-Zugriff über Klammer-Indexierung ist in der JavaScript-Sandbox blockiert.",
    ),
)


def audit_javascript_code(
    js_code: str,
    *,
    allow_file_ops: bool = False,
) -> SecurityAuditResult:
    """Analysiert JavaScript-Code statisch gegen die Qodely-Cheap-Sicherheitsrichtlinie.

    Hinweis: Eine erfolgreiche Syntaxprüfung stellt niemals eine Sicherheitsgarantie dar.
    """
    if "\x00" in js_code:
        return SecurityAuditResult(
            safe=False,
            findings=[
                SecurityFinding(
                    code="SEC000",
                    severity="error",
                    message="JavaScript-Code enthält unzulässige Null-Bytes.",
                    line=1,
                )
            ],
        )

    findings: list[SecurityFinding] = []
    seen: set[tuple[str, int]] = set()
    scrubbed = _scrub_c_like_code(js_code, allow_backtick=True)

    for code, pattern, message in _JS_RAW_DANGEROUS_PATTERNS:
        for match in pattern.finditer(js_code):
            line = _line_of_offset(js_code, match.start())
            if (code, line) not in seen:
                seen.add((code, line))
                findings.append(SecurityFinding(code=code, severity="error", message=message, line=line))

    rules = list(_JS_ALWAYS_BLOCKED_RULES)
    if not allow_file_ops:
        rules.extend(_JS_FILE_OP_RULES)

    for code, pattern, message in rules:
        for match in pattern.finditer(scrubbed):
            line = _line_of_offset(scrubbed, match.start())
            if (code, line) not in seen:
                seen.add((code, line))
                findings.append(SecurityFinding(code=code, severity="error", message=message, line=line))

    has_error = any(f.severity == "error" for f in findings)
    return SecurityAuditResult(safe=not has_error, findings=findings)


# Statische Java-Sicherheitsregeln (JDK-Sandbox)
_JAVA_ALWAYS_BLOCKED_RULES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "SEC210",
        re.compile(r"\b(?:Runtime|ProcessBuilder|ProcessHandle)\b"),
        "Prozess- und Laufzeitausführung ('Runtime'/'ProcessBuilder') ist in der Java-Sandbox blockiert.",
    ),
    (
        "SEC211",
        re.compile(
            r"\bSystem\s*\.\s*(?:load|loadLibrary|getenv|getProperties|getProperty|"
            r"setProperty|clearProperty|console|setSecurityManager|setIn|setOut|setErr)\b"
        ),
        "Sensible 'System.*'-Methoden (Umgebung/Native-Libs/Properties) sind in der Java-Sandbox blockiert.",
    ),
    (
        "SEC212",
        re.compile(r"\bnative\s+[\w<>\[\]]+\s+\w+\s*\("),
        "Native JNI-Methoden sind in der Java-Sandbox strikt blockiert.",
    ),
    (
        "SEC220",
        re.compile(
            r"\b(?:java\s*\.\s*lang\s*\.\s*reflect|java\s*\.\s*lang\s*\.\s*invoke|"
            r"java\s*\.\s*lang\s*\.\s*instrument|java\s*\.\s*lang\s*\.\s*management|"
            r"javax\s*\.\s*script|ScriptEngine|ClassLoader|MethodHandles|Unsafe|"
            r"sun\s*\.|com\s*\.\s*sun\s*\.|jdk\s*\.\s*internal)\b"
        ),
        "Reflection-, ClassLoader-, Scripting- und interne JVM-APIs sind in der Java-Sandbox blockiert.",
    ),
    (
        "SEC221",
        re.compile(
            r"\b(?:Class\s*\.\s*forName|getDeclaredMethod|getDeclaredField|"
            r"getDeclaredConstructor|setAccessible|getClassLoader)\b"
        ),
        "Dynamisches Laden von Klassen und Reflection-Zugriffe sind in der Java-Sandbox blockiert.",
    ),
    (
        "SEC230",
        re.compile(
            r"\b(?:java\s*\.\s*net|javax\s*\.\s*net|java\s*\.\s*rmi|java\s*\.\s*sql|"
            r"Socket|ServerSocket|DatagramSocket|URLConnection|HttpURLConnection|"
            r"HttpClient|InetAddress|Desktop)\b"
        ),
        "Netzwerk-, RMI-, SQL- und Desktop-APIs sind in der Java-Sandbox blockiert.",
    ),
    (
        "SEC235",
        re.compile(
            r"\b(?:new\s+Thread\b|ExecutorService|Executors|ForkJoinPool|"
            r"ThreadPoolExecutor|ScheduledExecutorService|CompletableFuture\s*\.\s*(?:runAsync|supplyAsync))"
        ),
        "Erzeugen neuer Threads/Executor-Pools ist in der Java-Sandbox blockiert.",
    ),
)

_JAVA_FILE_OP_RULES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "SEC240",
        re.compile(
            r"\b(?:java\s*\.\s*nio\s*\.\s*file|java\s*\.\s*io\s*\.\s*File|"
            r"FileInputStream|FileOutputStream|FileReader|FileWriter|RandomAccessFile|"
            r"PrintWriter|Files\s*\.|Paths\s*\.|Path\s*\.\s*of)\b"
        ),
        "Dateisystemzugriffe sind in der Java-Sandbox bei allow_file_ops=False blockiert.",
    ),
)

_JAVA_PATH_CALL_RE = re.compile(
    r'\b(?:Path\s*\.\s*of|Paths\s*\.\s*get|new\s+File)\s*\(\s*"((?:[^"\\]|\\.)*)"'
)
_JAVA_UNICODE_ESCAPE_RE = re.compile(r"\\u[0-9a-fA-F]{4}")


def audit_java_code(
    java_code: str,
    *,
    allow_file_ops: bool = False,
) -> SecurityAuditResult:
    """Analysiert Java-Code statisch gegen die Qodely-Cheap-Sicherheitsrichtlinie.

    Hinweis: Eine erfolgreiche Kompilierung (`javac`) stellt niemals eine Sicherheitsgarantie dar.
    """
    if "\x00" in java_code:
        return SecurityAuditResult(
            safe=False,
            findings=[
                SecurityFinding(
                    code="SEC000",
                    severity="error",
                    message="Java-Code enthält unzulässige Null-Bytes.",
                    line=1,
                )
            ],
        )

    findings: list[SecurityFinding] = []
    seen: set[tuple[str, int]] = set()
    scrubbed = _scrub_c_like_code(java_code, allow_backtick=False)

    # Java verarbeitet \uXXXX vor dem Lexen -> außerhalb von Strings strikt blockieren
    for match in _JAVA_UNICODE_ESCAPE_RE.finditer(scrubbed):
        line = _line_of_offset(scrubbed, match.start())
        if ("SEC205", line) not in seen:
            seen.add(("SEC205", line))
            findings.append(
                SecurityFinding(
                    code="SEC205",
                    severity="error",
                    message="Unicode-Escapes ('\\uXXXX') außerhalb von Strings sind in der Java-Sandbox blockiert.",
                    line=line,
                )
            )

    rules = list(_JAVA_ALWAYS_BLOCKED_RULES)
    if not allow_file_ops:
        rules.extend(_JAVA_FILE_OP_RULES)

    for code, pattern, message in rules:
        for match in pattern.finditer(scrubbed):
            line = _line_of_offset(scrubbed, match.start())
            if (code, line) not in seen:
                seen.add((code, line))
                findings.append(SecurityFinding(code=code, severity="error", message=message, line=line))

    if allow_file_ops:
        # Auch bei erlaubten Datei-Ops: nur relative Pfade innerhalb des Sandbox-Temp-Verzeichnisses!
        for match in _JAVA_PATH_CALL_RE.finditer(java_code):
            raw_path = match.group(1)
            if _is_unsafe_sandbox_path_literal(raw_path):
                line = _line_of_offset(java_code, match.start())
                if ("SEC241", line) not in seen:
                    seen.add(("SEC241", line))
                    findings.append(
                        SecurityFinding(
                            code="SEC241",
                            severity="error",
                            message=f"Dateipfad '{raw_path}' liegt außerhalb des erlaubten Sandbox-Temp-Verzeichnisses.",
                            line=line,
                        )
                    )

    has_error = any(f.severity == "error" for f in findings)
    return SecurityAuditResult(safe=not has_error, findings=findings)


def redact_secrets(text: str) -> str:
    """Maskiert versehentlich auftauchende API-Keys, Bearer-Tokens und Passwörter."""
    if not text:
        return text
    redacted = text
    for pattern, replacement in _SECRET_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted


def validate_safe_ai_output(
    raw_text: str,
    *,
    max_length: int = 20000,
) -> tuple[bool, str | None]:
    """Prüft rohe KI-Ausgaben vor dem Lexer/Parser auf Größe, Steuerzeichen und Python-Bypässe."""
    if not isinstance(raw_text, str):
        return False, "KI-Ausgabe muss eine Zeichenkette sein."

    if len(raw_text) > max_length:
        return (
            False,
            f"KI-Ausgabe überschreitet das zulässige Limit von {max_length} Zeichen.",
        )

    if "\x00" in raw_text:
        return False, "KI-Ausgabe enthält unzulässige Null-Bytes."

    if _DISALLOWED_CONTROL_CHARS_RE.search(raw_text):
        return False, "KI-Ausgabe enthält unzulässige Steuerzeichen."

    # Qodely-N-Literale und Kommentare ausblenden, um False-Positives in Texten zu vermeiden
    scrubbed = _QODELY_STRING_OR_COMMENT_RE.sub('N""', raw_text)

    for pattern, reason in _AI_BYPASS_PATTERNS:
        if pattern.search(scrubbed):
            return False, reason

    return True, None
