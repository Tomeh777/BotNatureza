"""Painel de Conflito (ferramenta do Assimilador) — ADAPTAÇÃO TÉCNICA do Cap. 6 (pág. 126-139,
numeração impressa 195-207).

Regras do livro refletidas aqui (pág. 198-205):
- Objetivo Principal: encerra o Conflito quando investida a quantidade de A exigida; cada via de
  conclusão é um Objetivo Principal autônomo (Fuga é um deles).
- Objetivo Secundário: dá efeitos/recompensas mas NÃO encerra a cena.
- Os A dos Infectados são investidos em Objetivos; C e A do Assimilador em ativações (fora do painel).
- Usos especiais de B (pág. 198): Adaptar Ação Anterior = cada B transfere 1 A de um objetivo para
  outro -> `transferir`.
- Ameaças têm Ativações; Neutralizada = dados e ativações somem (pág. 205).

O livro deixa a QUANTIDADE de A exigida a cargo do Assimilador (tabelas de balanceamento, pág. 207,
que NÃO estão neste PDF); por isso `necessario` é informado por ele — o bot não o inventa.
O bot só soma, compara e avisa; decisões narrativas continuam com o Assimilador.
"""
from __future__ import annotations

from .resources import RuleError


def _objetivo(texto: str, necessario: int | None, fuga: bool = False) -> dict:
    texto = texto.strip()
    if not texto:
        raise RuleError("Informe o texto do objetivo.")
    if necessario is not None and necessario < 1:
        raise RuleError("A quantidade de A exigida deve ser ≥ 1.")
    return {"texto": texto, "necessario": necessario, "progresso": 0, "cumprido": False, "fuga": fuga}


def novo_conflito(nome: str, objetivo_principal: str, necessario: int | None = None, *, fuga: bool = False) -> dict:
    if not nome.strip():
        raise RuleError("Informe o nome do Conflito.")
    return {"nome": nome.strip(), "rodada": 1,
            "principais": [_objetivo(objetivo_principal, necessario, fuga)],
            "secundarios": [], "ameacas": [], "condicionantes": [], "notas": []}


def _lista(c: dict, tipo: str) -> list:
    if tipo not in ("principal", "secundario"):
        raise RuleError("Tipo de objetivo inválido.")
    return c["principais"] if tipo == "principal" else c["secundarios"]


def _item(lista: list, idx: int, rotulo: str = "Item") -> dict:
    if not 1 <= idx <= len(lista):
        raise RuleError(f"{rotulo} {idx} não existe (há {len(lista)}).")
    return lista[idx - 1]


def adicionar_objetivo(c: dict, tipo: str, texto: str, necessario: int | None = None, fuga: bool = False) -> None:
    if fuga and tipo != "principal":
        raise RuleError("Fuga é um tipo de Objetivo Principal.")
    _lista(c, tipo).append(_objetivo(texto, necessario, fuga))


def adicionar(c: dict, tipo: str, texto: str) -> None:
    texto = texto.strip()
    if not texto:
        raise RuleError("Texto vazio.")
    if tipo == "ameaca":
        c["ameacas"].append({"nome": texto, "ativacoes": 0, "neutralizada": False})
    elif tipo == "condicionante":
        c["condicionantes"].append(texto)
    elif tipo == "nota":
        c["notas"].append(texto)
    else:
        raise RuleError("Tipo inválido.")


def investir(c: dict, tipo: str, indice: int, delta: int) -> dict:
    """Soma `delta` (A investidos; pode ser negativo para corrigir). Marca como cumprido ao
    atingir o exigido. Retorna {'cumprido': bool, 'encerra_conflito': bool}."""
    obj = _item(_lista(c, tipo), indice, "Objetivo")
    obj["progresso"] = max(0, obj["progresso"] + delta)
    if obj["necessario"] is not None:
        obj["cumprido"] = obj["progresso"] >= obj["necessario"]
    return {"cumprido": obj["cumprido"], "encerra_conflito": obj["cumprido"] and tipo == "principal"}


def marcar_cumprido(c: dict, tipo: str, indice: int, cumprido: bool = True) -> None:
    _item(_lista(c, tipo), indice, "Objetivo")["cumprido"] = cumprido


def transferir(c: dict, de: tuple[str, int], para: tuple[str, int], quantidade: int) -> int:
    """'Adaptar Ação Anterior' (pág. 198): cada B transfere 1 A de um objetivo para outro.
    Retorna a quantidade de B que os Infectados precisam ter gasto (= quantidade)."""
    if quantidade < 1:
        raise RuleError("Quantidade inválida.")
    origem = _item(_lista(c, de[0]), de[1], "Objetivo de origem")
    destino = _item(_lista(c, para[0]), para[1], "Objetivo de destino")
    if origem is destino:
        raise RuleError("Origem e destino são o mesmo objetivo.")
    if origem["progresso"] < quantidade:
        raise RuleError(f"O objetivo de origem só tem {origem['progresso']} A investidos.")
    investir(c, de[0], de[1], -quantidade)
    investir(c, para[0], para[1], quantidade)
    return quantidade


def resolvido(c: dict) -> list[dict]:
    """Objetivos Principais cumpridos (cada um é uma via de Resolução)."""
    return [o for o in c["principais"] if o["cumprido"]]


def ativacao_de_ameaca(c: dict, indice: int) -> None:
    a = _item(c["ameacas"], indice, "Ameaça")
    if a["neutralizada"]:
        raise RuleError("A Ameaça já foi neutralizada.")
    a["ativacoes"] += 1


def neutralizar(c: dict, indice: int, estado: bool = True) -> None:
    _item(c["ameacas"], indice, "Ameaça")["neutralizada"] = estado


def proxima_rodada(c: dict) -> int:
    c["rodada"] += 1
    return c["rodada"]
