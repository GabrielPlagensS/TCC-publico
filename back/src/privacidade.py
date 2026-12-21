"""Minimização de identificadores e proteção das planilhas locais."""
import re
import unicodedata

_CONTATO = re.compile(
    r"https?://\S+|www\.\S+|[\w.+-]+@[\w.-]+\.\w+|@\w+|"
    r"(?<!\d)(?:\+?\d[\s().-]*){9,15}(?!\d)", re.I
)
_FORMULA = re.compile(r"^[\s\ufeff\x00-\x1f]*[=+\-@＝＋－＠]|^[\t\r\n]")
_CONTROLES = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def reduzir(texto):
    return _CONTATO.sub("[oculto]", texto)


def minimizar(post):
    dados = {k: v for k, v in post.items() if k not in
             {"url", "post_id", "usuario", "autor", "username", "email", "user_id"}}
    dados["texto"] = reduzir(str(post["texto"]))
    return dados


def proteger(valor):
    if not isinstance(valor, str):
        return valor
    texto = _CONTROLES.sub("", valor)
    return "'" + texto if _FORMULA.match(texto) else texto


def restaurar(texto):
    return texto[1:] if texto.startswith("'") and _FORMULA.match(texto[1:]) else texto


def chave_texto(texto):
    normal = unicodedata.normalize("NFKC", reduzir(texto)).casefold()
    return " ".join(re.findall(r"\w+", normal.replace("[oculto]", "")))
