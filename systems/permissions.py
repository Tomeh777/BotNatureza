"""Permissões: Assimilador x jogador (lógica pura, testável sem Discord).

É Assimilador quem (a) tem o cargo configurado com /config cargo-assimilador ou
(b) tem a permissão 'Gerenciar Servidor' / é administrador (para poder configurar).
"""
from __future__ import annotations


def eh_assimilador(*, cargo_configurado: int | None, cargos_do_membro: set[int],
                   gerencia_servidor: bool, administrador: bool, dono: bool = False) -> bool:
    if dono or administrador or gerencia_servidor:
        return True
    return cargo_configurado is not None and cargo_configurado in cargos_do_membro


def pode_ver_ficha(*, assimilador: bool, solicitante_id: int, dono_id: int) -> bool:
    return assimilador or solicitante_id == dono_id


def pode_editar_aptidoes(*, assimilador: bool, criacao_concluida: bool) -> bool:
    """Jogador só edita Aptidões durante a criação; depois, só o Assimilador."""
    return assimilador or not criacao_concluida
