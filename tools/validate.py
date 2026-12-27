#!/usr/bin/env python3
"""Validador e gerador de catálogo da loja da comunidade do Elastik.

O robô valida FORMA, não intenção: patch é dado declarativo legível, e a
defesa de quem instala é ver as units no detalhe antes de ligar. As regras
de valor aqui espelham o PatchValidation do app.

Uso:
  validate.py diff    --author USUARIO --files arq1 [arq2 ...]
  validate.py patch   ARQUIVO --author USUARIO [--existing ARQUIVO] [--banned banned.json]
  validate.py catalog --root . --out catalog.json

Sai 0 se válido; sai 1 e imprime um motivo por linha se inválido.
"""
import argparse
import json
import math
import os
import re
import sys
from datetime import date

MAX_FILE_BYTES = 64 * 1024
MAX_UNITS = 50
MAX_NAME = 80
MAX_DESCRIPTION = 1000
MAX_STRING_VALUE = 500

PACKAGE_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]*(\.[a-zA-Z][a-zA-Z0-9_]*)+$")
IDENT_RE = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$]*$")
CLASS_RE = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$]*(\.[A-Za-z_$][A-Za-z0-9_$]*)*$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
VERSION_RE = re.compile(r"^\d+(\.\d+)*$")

PRIMITIVES = {"boolean", "byte", "char", "short", "int", "long", "float", "double"}
CANONICAL = {
    "boolean": "boolean", "java.lang.Boolean": "boolean",
    "int": "int", "java.lang.Integer": "int",
    "long": "long", "java.lang.Long": "long",
    "float": "float", "java.lang.Float": "float",
    "double": "double", "java.lang.Double": "double",
    "string": "string", "String": "string", "java.lang.String": "string",
    "null": "null",
}


def canonical_value_type(t):
    return CANONICAL.get(str(t).strip())


def canonical_declared_type(t):
    return canonical_value_type(t) or str(t).strip()


def value_error(override):
    """Espelha PatchValidation.valueError do app."""
    vtype = canonical_value_type(override.get("type", ""))
    if vtype is None:
        return f"tipo de valor não suportado: {override.get('type')}"
    raw = str(override.get("value", "")).strip()
    if vtype == "boolean":
        if raw not in ("true", "false"):
            return f'valor booleano precisa ser true ou false, não "{raw}"'
    elif vtype == "int":
        try:
            v = int(raw)
            if not (-2**31 <= v <= 2**31 - 1):
                raise ValueError
        except ValueError:
            return f'"{raw}" não é um número inteiro válido'
    elif vtype == "long":
        try:
            v = int(raw)
            if not (-2**63 <= v <= 2**63 - 1):
                raise ValueError
        except ValueError:
            return f'"{raw}" não é um número inteiro válido'
    elif vtype in ("float", "double"):
        try:
            v = float(raw)
            if not math.isfinite(v):
                raise ValueError
        except ValueError:
            return f'"{raw}" não é um número decimal válido'
    elif vtype == "string":
        if len(str(override.get("value", ""))) > MAX_STRING_VALUE:
            return f"valor string passa de {MAX_STRING_VALUE} caracteres"
    return None


def compatibility_error(override, declared_type, label):
    """Espelha PatchValidation.compatibilityError do app."""
    declared = canonical_declared_type(declared_type)
    if declared == "void":
        return f"{label}: método void não aceita valor forçado"
    if canonical_value_type(override.get("type", "")) == "null":
        if declared in PRIMITIVES:
            return f"{label}: null não serve pra tipo primitivo {declared_type}"
        return None
    vtype = canonical_value_type(override.get("type", ""))
    if vtype is None:
        return f"{label}: tipo de valor não suportado: {override.get('type')}"
    combines = vtype == declared or (
        vtype == "string" and declared in ("java.lang.CharSequence", "java.lang.Object")
    )
    if not combines:
        return f"{label}: valor do tipo {vtype} não combina com {declared_type}"
    err = value_error(override)
    return f"{label}: {err}" if err else None


def valid_declared_type(t, allow_void=False):
    t = str(t).strip()
    base = t[:-2] if t.endswith("[]") else t
    if base in PRIMITIVES:
        return True
    if allow_void and base == "void":
        return True
    return bool(CLASS_RE.match(base)) and "." in base or base in ("String",)


def parse_date(s):
    try:
        return date.fromisoformat(str(s))
    except ValueError:
        return None


def version_tuple(s):
    return tuple(int(p) for p in str(s).split("."))


def load_banned(path):
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("banned", [])
    return data if isinstance(data, list) else []


def validate_patch(patch, author, slug, existing=None, banned=None):
    errors = []
    if not isinstance(patch, dict):
        return ["o arquivo precisa conter um objeto JSON com um patch só"]
    if "patches" in patch:
        errors.append("um patch por arquivo: sem o envelope {patches: [...]}")

    name = str(patch.get("name", "")).strip()
    if not name:
        errors.append("campo obrigatório ausente: name")
    elif len(name) > MAX_NAME:
        errors.append(f"name passa de {MAX_NAME} caracteres")
    if re.search(r"\boficial\b|\bofficial\b", name, re.IGNORECASE):
        errors.append("o nome não pode se passar por oficial; selo vem da origem")

    description = str(patch.get("description", "")).strip()
    if not description:
        errors.append("campo obrigatório ausente: description")
    elif len(description) > MAX_DESCRIPTION:
        errors.append(f"description passa de {MAX_DESCRIPTION} caracteres")

    target = str(patch.get("targetPackage", "")).strip()
    if not target:
        errors.append("campo obrigatório ausente: targetPackage")
    elif not PACKAGE_RE.match(target):
        errors.append(f"targetPackage fora do formato de pacote: {target}")

    creator = str(patch.get("creator", "")).strip()
    if creator and creator.lower() != author.lower():
        errors.append(
            f"creator ({creator}) diverge do autor da pasta ({author}); "
            "quem exibe é o usuário do GitHub"
        )
    origin = str(patch.get("origin", "")).strip()
    if origin and origin != "community":
        errors.append("origin é injetado pelo robô como community; não declare outro")
    store_id = f"{author}/{slug}"
    declared_id = str(patch.get("storeId", "")).strip()
    if declared_id and declared_id != store_id:
        errors.append(f"storeId é derivado do caminho ({store_id}); não declare outro")

    published = parse_date(patch.get("publishedAt", ""))
    updated = parse_date(patch.get("updatedAt", ""))
    if published is None:
        errors.append("publishedAt obrigatório no formato AAAA-MM-DD")
    if updated is None:
        errors.append("updatedAt obrigatório no formato AAAA-MM-DD")
    if published and updated:
        if updated < published:
            errors.append("updatedAt anterior ao publishedAt")
        if updated > date.today():
            errors.append("updatedAt no futuro")

    version = str(patch.get("patchVersion", "")).strip()
    if not version:
        errors.append("campo obrigatório ausente: patchVersion")
    elif not VERSION_RE.match(version):
        errors.append(f"patchVersion fora do formato numérico: {version}")

    if existing is not None:
        old_version = str(existing.get("patchVersion", "")).strip()
        if VERSION_RE.match(version) and VERSION_RE.match(old_version):
            if version_tuple(version) <= version_tuple(old_version):
                errors.append(
                    f"atualização precisa de patchVersion maior que {old_version}"
                )
        if str(existing.get("publishedAt", "")) != str(patch.get("publishedAt", "")):
            errors.append("publishedAt não muda em atualização")

    for entry in banned or []:
        sid = str(entry.get("storeId", ""))
        if sid == store_id:
            errors.append("este patch está banido e não volta pra loja")
        if sid == f"{author}/*":
            errors.append("autor banido: novos patches não entram")

    units = patch.get("units")
    if not isinstance(units, list) or not units:
        errors.append("units obrigatório com pelo menos uma unit")
        units = []
    if len(units) > MAX_UNITS:
        errors.append(f"passa de {MAX_UNITS} units")

    seen_signatures = set()
    for i, unit in enumerate(units):
        label = f"unit {i + 1}"
        if not isinstance(unit, dict):
            errors.append(f"{label}: precisa ser um objeto")
            continue
        class_name = str(unit.get("className", "")).strip()
        method_name = str(unit.get("methodName", "")).strip()
        if not CLASS_RE.match(class_name):
            errors.append(f"{label}: className fora do formato: {class_name!r}")
        if not (IDENT_RE.match(method_name) or method_name == "<init>"):
            errors.append(f"{label}: methodName fora do formato: {method_name!r}")
        params = unit.get("parameterTypes", [])
        if not isinstance(params, list) or not all(
            isinstance(p, str) and valid_declared_type(p) for p in params
        ):
            errors.append(f"{label}: parameterTypes com tipo inválido")
            params = []
        return_type = str(unit.get("returnType", "boolean")).strip()
        if not valid_declared_type(return_type, allow_void=True):
            errors.append(f"{label}: returnType inválido: {return_type!r}")

        signature = f"{class_name}#{method_name}({','.join(params)})"
        if signature in seen_signatures:
            errors.append(f"{label}: unit duplicada pro mesmo método ({method_name})")
        seen_signatures.add(signature)

        return_override = unit.get("returnOverride")
        if return_override is not None:
            if not isinstance(return_override, dict):
                errors.append(f"{label} · Retorno: precisa ser objeto {{type, value}}")
            else:
                err = compatibility_error(return_override, return_type, f"{label} · Retorno")
                if err:
                    errors.append(err)
        arg_overrides = unit.get("argumentOverrides", {})
        if not isinstance(arg_overrides, dict):
            errors.append(f"{label}: argumentOverrides precisa ser objeto")
            arg_overrides = {}
        for key, override in arg_overrides.items():
            try:
                index = int(key)
            except (TypeError, ValueError):
                errors.append(f"{label}: índice de argumento inválido: {key!r}")
                continue
            if index < 0 or index >= len(params):
                errors.append(
                    f"{label} · Argumento #{index + 1}: o método só tem "
                    f"{len(params)} parâmetro(s)"
                )
            elif not isinstance(override, dict):
                errors.append(f"{label} · Argumento #{index + 1}: precisa ser objeto")
            else:
                err = compatibility_error(
                    override, params[index], f"{label} · Argumento #{index + 1}"
                )
                if err:
                    errors.append(err)

        enabled = unit.get("enabled", True)
        execute_original = unit.get("executeOriginal", True)
        if enabled and execute_original and return_override is None and not arg_overrides:
            errors.append(
                f"{label}: unit ligada sem nenhum override e executando o "
                "original não faz nada; força um valor, desliga a execução "
                "do original ou desliga a unit"
            )
    return errors


def validate_diff(author, files):
    errors = []
    if len(files) != 1:
        errors.append(
            f"o PR precisa tocar exatamente um arquivo de patch; tocou {len(files)}"
        )
        return errors
    path = files[0].replace("\\", "/")
    parts = path.split("/")
    if len(parts) != 3 or parts[0] != "patches" or not parts[2].endswith(".json"):
        errors.append(
            "o arquivo precisa estar em patches/<seu-usuario>/<nome-do-patch>.json"
        )
        return errors
    if parts[1].lower() != author.lower():
        errors.append(
            f"pasta alheia: o patch vai em patches/{author}/, não em patches/{parts[1]}/"
        )
    slug = parts[2][:-5]
    if not SLUG_RE.match(slug):
        errors.append("nome do arquivo em minúsculas, números e hífen")
    return errors


def generate_catalog(root, out):
    banned = load_banned(os.path.join(root, "banned.json"))
    banned_ids = {str(e.get("storeId", "")) for e in banned}
    patches = []
    base = os.path.join(root, "patches")
    for author in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        folder = os.path.join(base, author)
        if not os.path.isdir(folder):
            continue
        for filename in sorted(os.listdir(folder)):
            if not filename.endswith(".json"):
                continue
            slug = filename[:-5]
            store_id = f"{author}/{slug}"
            if store_id in banned_ids or f"{author}/*" in banned_ids:
                continue
            with open(os.path.join(folder, filename), encoding="utf-8") as f:
                patch = json.load(f)
            errors = validate_patch(patch, author, slug, banned=banned)
            if errors:
                raise SystemExit(f"{store_id} inválido no repo: {'; '.join(errors)}")
            patch = dict(patch)
            patch["id"] = store_id
            patch["storeId"] = store_id
            patch["origin"] = "community"
            patch["creator"] = author
            patch.setdefault("enabled", False)
            patches.append(patch)
    catalog = {"version": 3, "patches": patches}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return len(patches)


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)

    p_diff = sub.add_parser("diff")
    p_diff.add_argument("--author", required=True)
    p_diff.add_argument("--files", nargs="+", required=True)

    p_patch = sub.add_parser("patch")
    p_patch.add_argument("file")
    p_patch.add_argument("--author", required=True)
    p_patch.add_argument("--existing")
    p_patch.add_argument("--banned")

    p_catalog = sub.add_parser("catalog")
    p_catalog.add_argument("--root", default=".")
    p_catalog.add_argument("--out", default="catalog.json")

    args = parser.parse_args()

    if args.command == "diff":
        errors = validate_diff(args.author, args.files)
    elif args.command == "patch":
        if os.path.getsize(args.file) > MAX_FILE_BYTES:
            errors = [f"arquivo passa de {MAX_FILE_BYTES // 1024} KB"]
        else:
            slug = os.path.splitext(os.path.basename(args.file))[0]
            with open(args.file, encoding="utf-8") as f:
                try:
                    patch = json.load(f)
                except json.JSONDecodeError as e:
                    print(f"- JSON inválido: {e}")
                    return 1
            existing = None
            if args.existing and os.path.exists(args.existing):
                with open(args.existing, encoding="utf-8") as f:
                    existing = json.load(f)
            errors = validate_patch(
                patch, args.author, slug, existing=existing,
                banned=load_banned(args.banned),
            )
    else:
        count = generate_catalog(args.root, args.out)
        print(f"catalog.json gerado com {count} patch(es)")
        return 0

    if errors:
        for error in errors:
            print(f"- {error}")
        return 1
    print("válido")
    return 0


if __name__ == "__main__":
    sys.exit(main())
