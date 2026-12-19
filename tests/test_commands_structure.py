"""Verificação ESTRUTURAL dos comandos sem discord.py instalado.

Se o discord.py real estiver instalado, usa-o apenas para importar os módulos.
Caso contrário injeta um stub que REGISTRA cada comando e valida as restrições da API
do Discord que costumam quebrar no carregamento:
  - nome de comando: minúsculo, 1-32 chars [-_\\w];  descrição: 1-100 chars
  - describe()/choices()/autocomplete() só podem citar parâmetros que existem
  - máx. 25 choices, nome/valor ≤ 100 chars
NÃO substitui um teste com o bot conectado ao Discord (ver README).
"""
import importlib
import inspect
import re
import sys
import types

import pytest

REGISTRO: list[dict] = []


def _instalar_stub():
    class Qualquer:
        def __init__(self, *a, **k): ...
        def __getattr__(self, n): return Qualquer()
        def __call__(self, *a, **k): return Qualquer()
        def __getitem__(self, k): return Qualquer()
        def __or__(self, o): return self
        __ror__ = __or__

    def passa(*a, **k):
        def deco(f):
            return f
        return deco

    class Cmd:
        def __init__(self, f, nome, desc, grupo):
            self.f, self.nome, self.desc, self.grupo, self.ac = f, nome, desc, grupo, []
            REGISTRO.append({"f": f, "nome": nome, "desc": desc, "grupo": grupo, "cmd": self})

        def autocomplete(self, param):
            def deco(fn):
                self.ac.append(param)
                return fn
            return deco

    def meta(f, chave, valor):
        d = getattr(f, "_meta", {})
        d.setdefault(chave, {}).update(valor)
        f._meta = d
        return f

    def describe(**kw):
        return lambda f: meta(f, "describe", kw)

    def choices(**kw):
        return lambda f: meta(f, "choices", kw)

    def command(*, name=None, description="...", grupo=None):
        def deco(f):
            return Cmd(f, name or f.__name__, description, grupo)
        return deco

    class Group:
        def __init__(self, *, name, description, guild_only=False, **k):
            self.name, self.description = name, description
            REGISTRO.append({"grupo_def": name, "desc": description})

        def command(self, *, name=None, description="..."):
            return command(name=name, description=description, grupo=self.name)

    class Choice:
        def __init__(self, *, name, value): self.name, self.value = name, value
        def __class_getitem__(cls, k): return cls

    class Cog:
        def __init_subclass__(cls, **k): ...
        @staticmethod
        def listener(*a, **k): return passa()

    class Bot:
        def __init__(self, *a, **k): ...

    class View:
        def __init__(self, *a, **k): ...

    app = types.ModuleType("discord.app_commands")
    app.command = command
    app.Group = Group
    app.Choice = Choice
    app.describe, app.choices = describe, choices
    app.guild_only = passa
    app.check = passa
    app.Range = Qualquer()
    app.CheckFailure = type("CheckFailure", (Exception,), {})
    app.AppCommandError = Exception
    ext = types.ModuleType("discord.ext")
    cmds = types.ModuleType("discord.ext.commands")
    cmds.Cog, cmds.Bot = Cog, Bot
    cmds.when_mentioned = lambda *a: []
    ext.commands = cmds
    ui = types.ModuleType("discord.ui")
    ui.View, ui.Select, ui.Button = View, Qualquer, Qualquer
    d = types.ModuleType("discord")
    d.app_commands, d.ext, d.ui = app, ext, ui
    for n in ("Interaction", "Member", "Role", "Embed", "Object", "Message", "HTTPException", "SelectOption",
              "ButtonStyle", "Intents", "abc"):
        setattr(d, n, Qualquer())
    d.abc = types.SimpleNamespace(User=Qualquer())
    sys.modules.update({"discord": d, "discord.app_commands": app, "discord.ext": ext,
                        "discord.ext.commands": cmds, "discord.ui": ui})
    return True


try:
    import discord  # noqa: F401
    STUB = False
except ImportError:
    STUB = _instalar_stub()

MODULOS = ["commands.character_commands", "commands.dice_commands", "commands.assimilation_commands",
           "commands.recovery_commands", "commands.admin_commands", "commands.conflict_commands",
           "commands.help_commands"]


@pytest.mark.parametrize("mod", MODULOS)
def test_modulo_importa(mod):
    importlib.import_module(mod)


def test_bot_lista_todos_os_cogs_existentes():
    src = open("bot.py", encoding="utf-8").read()
    listados = re.findall(r'"(commands\.[a-z_]+)"', src)
    assert sorted(listados) == sorted(MODULOS)
    for m in listados:
        assert hasattr(importlib.import_module(m), "setup")


@pytest.mark.skipif(not STUB, reason="validação via stub; com discord.py real teste carregando o bot")
def test_restricoes_da_api_de_comandos():
    for m in MODULOS:
        importlib.import_module(m)
    comandos = [r for r in REGISTRO if "cmd" in r]
    assert len(comandos) >= 60, len(comandos)
    vistos = set()
    for r in comandos:
        nome, desc, f = r["nome"], r["desc"], r["f"]
        assert re.fullmatch(r"[-_a-z0-9]{1,32}", nome), f"nome inválido: {nome}"
        assert 1 <= len(desc) <= 100, f"descrição de /{nome} com {len(desc)} chars"
        chave = (r["grupo"], nome)
        assert chave not in vistos, f"comando duplicado {chave}"
        vistos.add(chave)
        params = set(inspect.signature(f).parameters) - {"self", "inter", "interaction"}
        meta = getattr(f, "_meta", {})
        for k, v in meta.get("describe", {}).items():
            assert k in params, f"describe cita '{k}' que não é parâmetro de /{nome}"
            assert len(v) <= 100, f"descrição do parâmetro {k} de /{nome} com {len(v)} chars"
        for k, lista in meta.get("choices", {}).items():
            assert k in params, f"choices cita '{k}' que não é parâmetro de /{nome}"
            assert len(lista) <= 25
            for c in lista:
                assert len(str(c.name)) <= 100 and len(str(c.value)) <= 100
        for p in r["cmd"].ac:
            assert p in params, f"autocomplete cita '{p}' que não é parâmetro de /{nome}"
        assert len(params) <= 25
    for g in (r for r in REGISTRO if "grupo_def" in r):
        assert re.fullmatch(r"[-_a-z0-9]{1,32}", g["grupo_def"]) and 1 <= len(g["desc"]) <= 100
