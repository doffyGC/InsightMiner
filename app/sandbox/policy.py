"""
What a model-written pandas expression may contain, checked on its syntax tree before it runs.

The first of three layers (see app/sandbox/__init__.py): an allow-list of syntax and names, and a
block-list of attributes that reach the file system, the network or Python's internals.
"""
import ast

# builtins an expression may call
SAFE_BUILTINS = {
    "len": len, "sum": sum, "min": min, "max": max, "abs": abs, "round": round,
    "sorted": sorted, "list": list, "dict": dict, "set": set, "tuple": tuple,
    "str": str, "int": int, "float": float, "bool": bool, "range": range,
    "zip": zip, "enumerate": enumerate, "any": any, "all": all, "reversed": reversed,
}
MODULES = {"df", "pd", "np"}

ALLOWED_NODES = (
    ast.Expression, ast.Call, ast.Attribute, ast.Name, ast.Load, ast.Store, ast.Constant, ast.Subscript,
    ast.Slice, ast.Tuple, ast.List, ast.Dict, ast.Set, ast.Compare, ast.BoolOp, ast.BinOp, ast.UnaryOp,
    ast.IfExp, ast.keyword, ast.Lambda, ast.arguments, ast.arg, ast.ListComp, ast.SetComp, ast.DictComp,
    ast.GeneratorExp, ast.comprehension, ast.JoinedStr, ast.FormattedValue,
    ast.operator, ast.cmpop, ast.unaryop, ast.boolop,
)

# attributes that write or read files, reach the network or the interpreter, or open windows
BLOCKED_ATTRIBUTES = {
    "to_csv", "to_excel", "to_parquet", "to_pickle", "to_json", "to_sql", "to_hdf", "to_feather",
    "to_stata", "to_html", "to_latex", "to_clipboard", "to_xml", "to_orc", "to_gbq", "to_markdown",
    "tofile", "dump", "dumps", "save", "savez", "savez_compressed", "savetxt", "load", "loadtxt",
    "fromfile", "genfromtxt", "memmap", "fromregex", "DataSource",
    "io", "api", "ctypeslib", "f2py", "testing", "lib", "os", "sys", "builtins", "subprocess",
    "format", "format_map",  # "{0.__class__}".format(x) reaches attributes the tree never shows
    "plot", "hist", "boxplot",
    # changing the data in place would leak into the next query
    "insert", "pop", "update", "fill", "sort", "put", "itemset", "resize", "setflags", "copyto", "place",
    "putmask", "setdefault",
}
BLOCKED_PREFIXES = ("_", "read_")
STRING_QUERIES = {"query", "eval"}  # pandas parses these strings itself, and "@name" reaches variables


class UnsafeExpression(ValueError):
    pass


def bound_names(tree: ast.AST) -> set[str]:
    """Names a lambda or comprehension introduces (x in `lambda x: ...`, `for x in ...`)."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.arg):
            names.add(node.arg)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.add(node.id)
    return names


def check(code: str) -> ast.Expression:
    """The parsed expression, or UnsafeExpression saying what is not allowed. A typo stays a SyntaxError."""
    try:
        tree = ast.parse(code.strip(), mode="eval")
    except SyntaxError:
        try:
            ast.parse(code.strip(), mode="exec")
        except SyntaxError:
            raise
        raise UnsafeExpression("only a single expression is allowed: no statements, assignments or imports") from None
    local = bound_names(tree)
    for node in ast.walk(tree):
        if not isinstance(node, ALLOWED_NODES):
            raise UnsafeExpression(f"{type(node).__name__} is not allowed in an expression")
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) \
                and node.id not in MODULES | set(SAFE_BUILTINS) | local:
            raise UnsafeExpression(f"name '{node.id}' is not available (use df, pd, np)")
        if isinstance(node, ast.Attribute) and (node.attr in BLOCKED_ATTRIBUTES or node.attr.startswith(BLOCKED_PREFIXES)):
            raise UnsafeExpression(f"'.{node.attr}' is not allowed")
        if isinstance(node, ast.keyword) and node.arg == "inplace":
            raise UnsafeExpression("inplace changes are not allowed; queries only read the data")
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and "__" in node.value:
            raise UnsafeExpression("strings with '__' are not allowed")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in STRING_QUERIES:
            text = node.args[0] if node.args else None
            if not (isinstance(text, ast.Constant) and isinstance(text.value, str)) or "@" in text.value:
                raise UnsafeExpression(f".{node.func.attr}() takes a plain string, without '@' variables")
    return tree
