# Assimilação RPG Bot — Especificação técnica das mecânicas

Legenda: **[OFICIAL]** regra descrita no livro · **[TÉCNICA]** adaptação necessária ao Discord, sem alterar a regra · **[PERSONALIZAÇÃO]** recurso extra (exige aprovação).
Páginas: número do PDF enviado (146 págs.); página impressa ≈ PDF + 28/29.
Notação preservada: D/E/S = Níveis · d/e/s = Pontos · P = Penalidade Padrão.

> **Fora do escopo por instrução:** XP e inventário/equipamentos. Nada disso existe no bot.

## 1. Dados e conversão (módulos `systems/conversion.py`, `systems/dice.py`)
| Regra | Tipo | Pág. livro |
|---|---|---|
| d6 = Instinto, d10 = Conhecimento/Prática, d12 = Rolagem Assimilada | OFICIAL | 41, 43 |
| Tabela de conversão (faces → A/B/C), função única `convert_face` | OFICIAL (tabela) / TÉCNICA (função central) | 43 |
| Notação `36 21 22` = 3d6 2d10 2d12 (também aceita `3d6 2d10`) | OFICIAL (notação) / TÉCNICA (parser) | 41 |
| Limite de 25 dados por rolagem | TÉCNICA (proteção) | — |
| RNG injetável (testes determinísticos) | TÉCNICA | — |

Tabela: d6: 3,4→C; 5→BC; 6→A; 1–2 vazio. d10: + 7→AA, 8→AB, 9→ABC, 10→AAC. d12: + 11→ABBC, 12→CC.

## 2. Rolagem e Roll and Keep (`systems/rolls.py`, `commands/dice_commands.py`)
| Regra | Tipo | Pág. |
|---|---|---|
| Manter 1 dado por padrão; o jogador escolhe quais (nunca automático) | OFICIAL | 41, 59 |
| Manter extra: Origem (1x/sessão), Empenho (1 d antes da rolagem), Agir por Instinto | OFICIAL | 41, 59, 60 |
| Rolagem Assimilada: custa 1 e (ou 2 d sem e); segundo Instinto substitui Conhecimento/Prática; todos viram d12; +1 dado mantido; sem apoio; B não anula C em Ação Simples | OFICIAL | 41, 60 |
| Perseverança: 1 d ignora 1 penalidade | OFICIAL | 59 |
| B anula C (ação simples); B ignora penalidade (BB em S1) | OFICIAL | 59, 67 |
| Seleção de dados mantidos por Select + botão confirmar; ajustes em segundo passo | TÉCNICA | — |
| Embed mostra quem rolou, personagem, aptidão, dados, símbolos, mantidos, resultado, custos (antes→depois) | OFICIAL (requisito do projeto) | — |
| Histórico persistente e consulta por id | TÉCNICA | — |

## 3. Aptidões e fichas (`systems/aptitudes.py`, `systems/characters.py`)
| Regra | Tipo | Pág. |
|---|---|---|
| 6 Instintos (d6): Potência, Resolução, Reação, Percepção, Sagacidade, Influência | OFICIAL | Cap. 2 |
| 6 Conhecimentos e 6 Práticas (d10), lista conforme o livro | OFICIAL | Cap. 2 |
| Criação: Instintos 9 pts (mín. 1, máx. 3); Conhecimentos+Práticas 7 pts (máx. 2 cada) | OFICIAL | 74–91 |
| Características (49 cadastradas), 2 Propósitos Pessoais + 1 Coletivo, Origens (Evento Marcante + Ocupação), Geração | OFICIAL | 74–91 |
| Persistência SQLite, 1 personagem por jogador por servidor | TÉCNICA | — |
| Histórico de alterações da ficha (`audit_log`) | TÉCNICA | — |

## 4. Cabo de Guerra, Determinação, Assimilação (`systems/resources.py`)
| Regra | Tipo | Pág. |
|---|---|---|
| D + E = 10, padrão D9/E1 | OFICIAL | 58, 59, 81 |
| Gastar/perder o último d → Estado Suscetível | OFICIAL | 58 |
| Perda com d=0: −1 D, +1 E; novo nível começa cheio; Teste de Assimilação | OFICIAL | 58, 81 |
| Sem e, 1 e custa 2 d | OFICIAL | 41, 60 |
| e recupera ao fim de cada cena | OFICIAL | 59 |
| d recupera por repouso completo, atividades, Propósitos | OFICIAL | 62 |
| Clareza de Propósito: recuperar 1 D **ou** neutralizar 1 C de Inoportuna | OFICIAL | 62 |

## 5. Saúde e Recuperação
| Regra | Tipo | Pág. |
|---|---|---|
| 6 níveis; cada um com 1 + Potência + Resolução pontos; dano transborda | OFICIAL | 65–67 |
| S6 Saudável, S5, S4 (sem efeito mecânico além do nível), S3 −1A, S2 −2A (tratamento), S1 incapacitado (BB para agir) | OFICIAL | 66–67, 82 |
| Recuperação: S6/S5 diária, S4/S3 semanal, S2/S1 só com tratamento | OFICIAL | 67 |
| Medicina: cada A mantido eleva o nível efetivo, cada C reduz | OFICIAL | 52 |
| Dano rolado em d10, cada símbolo = 1 dano | OFICIAL | 67 |

## 6. Assimilações, Mutações (`systems/mutations.py`, `systems/assimilation.py`, `data/assimilacoes.json`)
- 52 cartas (13 Evolutivas ♥, 13 Adaptativas ♦, 13 Inoportunas ♠, 13 Singulares ♣), 273 mutações. **[OFICIAL]** (págs. 93–125 do PDF)
- Teste de Assimilação: 1d10 + 1d12 por nível E; A→Evolutiva, B→Adaptativa, C→Inoportuna; limite 10 C acumulados = personagem perdido. **[OFICIAL]** p.124
- Sorteio de cartas sem reposição. **[TÉCNICA]**
- Efeitos automáticos aplicados apenas quando o texto segue um molde inequívoco (bônus de aptidão, +A, anular C, trocar B por A etc.). Demais mutações aparecem como **lembrete manual**. **[TÉCNICA]**

## 7. Conflito (`systems/conflicts.py`)
Objetivos Principais (vários; Fuga é um tipo) e Secundários, A necessário definido pelo Assimilador, Ameaças, Condicionantes, rodadas, Adaptar Ação Anterior (cada B move 1 A). Em Conflito B **não** anula C. **[OFICIAL]** (PDF 126–139). Rastreador em si: **[TÉCNICA]**. As tabelas de balanceamento (p.207 impressa) não estão neste PDF — o bot não sugere valores.

## 8. Ferramentas do Assimilador e permissões
Assimilador = cargo configurado com `/config cargo-assimilador` ou permissão Gerenciar Servidor/Administrador. **[TÉCNICA]**. Jogadores só veem/editam a própria ficha.

---
## DÚVIDAS PARA SUA APROVAÇÃO
Nenhuma foi implementada como regra oficial além do indicado. Responda a cada uma para eu ajustar.

1. **Fim do Estado Suscetível.** Glossário: "finalize uma Recuperação"; Cap. 4: "concluir a Assimilação". Implementado: sai ao concluir a Assimilação, ou ao recuperar d se não houver Assimilação em curso. Há toggle manual `/mestre suscetivel`.
2. **Saúde S2.** p.66 diz "1 d para agir sem penalidade"; p.67 diz "AA e 1 d". Implementado p.67 + tabela.
3. **Quantidade de recuperação.** Natural = Potência+1; com tratamento médico = Potência+Resolução. Confirmar.
4. **Clareza "recuperar um D".** Implementado: teto de d sobe +1 nível, d atual mantido.
5. **"Anule C".** Implementado como 1 C por efeito.
6. **Perda de d em excesso.** Uma queda de nível por evento de perda.
7. **Pagamento parcial de e.** Usa o e existente; só o que falta custa 2 d cada.
8. **Custos mistos** (Adaptativas/Singulares, ex.: B+A): tratados como gastar os mesmos símbolos do resultado.
9. **Orçamento de criação.** "7 pontos" de C/P vs "7 XP" de Características. Implementado: 7 pts C/P (máx. 2) + 7 pts onde subir C/P acima de 2 custa 2× o nível. Confirmar.
10. **Limites por rodada** (Empenho, Perseverança 1x/rodada): **não** impostos pelo bot; só lembrete.
11. **Dado extra de Origem**: tratado como opcional (revisar texto da p.41).
12. **Singulares:** só 39 mutações em 13 cartas; as págs. impressas 155–156 e 159–160 não estão neste PDF "enxuto", então o catálogo pode estar incompleto.
13. **Transcrição das cartas** foi feita visualmente por sub-agentes (ícones não extraem do PDF). Recomendo revisão humana; o ícone `[P]` em "Esquiva Precisa" não foi identificado.
14. **Progressão de aptidões:** sem XP, o Assimilador ajusta com `/mestre aptidao`.

## Cobertura da leitura (transparência)
Li diretamente as regras centrais (dados, Cap. 4, Saúde, Assimilação, criação) e parte do Conflito (PDF 130, 131, 133, 134, 137). O catálogo de cartas e as Características foram transcritos por sub-agentes, com conferência por amostragem. **Não li** as descrições de aptidões (PDF 18–23, 25–28) nem Conflito 128–129, 132, 135–136, 138–139. Equipamentos, Refúgios, Regiões, Crises, Doenças e Recursos (PDF 63–89) não foram implementados (inventário fora do escopo). A ficha oficial em imagem não está no PDF; os campos vêm do Cap. 2.
