"""Resumos das regras oficiais para /regras (cada um com a página do livro).
Somente o que foi verificado no livro; dúvidas ficam em docs/ESPECIFICACAO.md."""

TOPICOS = {
    "dados": {
        "titulo": "Dados e Aptidões",
        "paginas": "pág. 41-43 e glossário (pág. 140)",
        "texto": ("Três dados: **d6** (Instinto), **d10** (Conhecimentos e Práticas) e **d12** (Rolagem Assimilada).\n"
                  "Um teste combina **1 Instinto** (d6 por nível) com, opcionalmente, **1 Conhecimento ou Prática** (d10 por nível).\n"
                  "Instintos: Influência, Percepção, Potência, Reação, Resolução, Sagacidade.\n"
                  "Conhecimentos: Biologia, Erudição, Engenharia, Geografia, Medicina, Segurança.\n"
                  "Práticas: Armas, Atletismo, Expressão, Furtividade, Manufaturas, Sobrevivência.\n"
                  "Notação dos ícones: `36 21 22` = 3d6, 2d10, 2d12."),
    },
    "conversao": {
        "titulo": "Conversão de faces em símbolos",
        "paginas": "pág. 43",
        "texto": ("**A = Sucesso · B = Adaptação · C = Pressão.** Os resultados são símbolos, não números.\n"
                  "Somam-se os símbolos dos dados **mantidos**."),
    },
    "manter": {
        "titulo": "Roll and Keep (manter dados)",
        "paginas": "pág. 41 e 59",
        "texto": ("Por padrão mantém-se **apenas 1 dado**. Formas de manter mais:\n"
                  "• ativar uma **Origem** (cada Origem 1x por sessão);\n"
                  "• **Empenho**: 1 d antes da rolagem (máx. 1x por rodada);\n"
                  "• **Rolagem Assimilada** (Agir por Instinto): mantém 1 dado adicional.\n"
                  "Mutações podem conceder dados adicionais. Você escolhe quais dados manter."),
    },
    "assimilada": {
        "titulo": "Rolagem Assimilada (Agir por Instinto)",
        "paginas": "pág. 41 e 60",
        "texto": ("Gasta **1 e** (ou **2 d** se não houver e). Escolhe-se um **segundo Instinto** (pode repetir o primeiro) "
                  "no lugar do Conhecimento/Prática; **todos os dados viram d12** e mantém-se um dado adicional.\n"
                  "Quem age por instinto **não pode receber ações de apoio** e **não pode usar B para anular C** em Ações Simples.\n"
                  "O(a) Assimilador(a) pode se opor ao Instinto escolhido pela narrativa."),
    },
    "cabo": {
        "titulo": "Cabo de Guerra (Determinação × Assimilação)",
        "paginas": "pág. 58-60 e 81",
        "texto": ("**D** (Nível de Determinação) + **E** (Nível de Assimilação) = **10**. Padrão: D 9 / E 1.\n"
                  "O Nível dá o máximo de pontos: **d** (Determinação) e **e** (Assimilação).\n"
                  "Gastar ou perder o último d → **Estado Suscetível** (não pode gastar d).\n"
                  "Perda de d com os pontos zerados: **−1 D, +1 E**; o nível inferior começa completo, mas sem poder usar d até "
                  "completar a Assimilação; o novo e pode ser usado de imediato; exige **Teste de Assimilação**.\n"
                  "Sem e, cada e custa **2 d**. Os e voltam ao máximo no **fim de cada cena**."),
    },
    "determinacao": {
        "titulo": "Usos de Determinação",
        "paginas": "pág. 59",
        "texto": ("**Empenho**: 1 d antes de rolar para manter 1 dado adicional (1x por rodada).\n"
                  "**Perseverança**: 1 d para ignorar uma penalidade em Ação (1 por rodada).\n"
                  "Recupera-se d: repouso completo em condições ideais (**1 + Resolução**), atividades de recompensa/êxito/"
                  "descanso e realização de Propósitos (Clareza de Propósito)."),
    },
    "saude": {
        "titulo": "Saúde",
        "paginas": "pág. 65-67 e 82",
        "texto": ("Seis Níveis (S 6 a 1), cada um com **1 + Potência + Resolução** pontos s. O dano marca pontos e o excedente "
                  "passa ao nível seguinte.\n"
                  "S6 Saudável · S5 Escoriação (sem efeito) · S4 Laceração e S3 Ferimentos (−1 A em todos os testes) · "
                  "S2 Debilitação (−2 A, só se recupera com tratamento médico) · S1 Incapacitação (inconsciente; agir exige BB).\n"
                  "Ignorar penalidade: 1 B (2 B no S1) ou Perseverança (1 d)."),
    },
    "recuperacao": {
        "titulo": "Recuperação",
        "paginas": "pág. 65-67",
        "texto": ("Tempo de Recuperação por Nível: **S6/S5** repouso completo (diário) · **S4/S3** repouso semanal · "
                  "**S2/S1** não se recupera sem tratamento médico.\n"
                  "Cada Recuperação regenera pontos s (Potência + 1; com tratamento médico, Potência + Resolução).\n"
                  "Teste de Medicina: cada A mantido sobe o nível efetivo para fins de recuperação; cada C o reduz."),
    },
    "teste_assimilacao": {
        "titulo": "Teste de Assimilação e mutações",
        "paginas": "pág. 122-124",
        "texto": ("Ao perder um Nível D: rola **1d10 + 1d12 por Nível E** (o novo incluso); **todos** os dados contam.\n"
                  "Cada **A** = 1 carta Evolutiva, cada **B** = 1 Adaptativa, cada **C** = 1 Inoportuna. As cartas são sorteadas no "
                  "próximo momento calmo/repouso e as mutações compradas com os símbolos obtidos (todos precisam ser gastos).\n"
                  "Se as **C acumuladas** em Inoportunas + as C do teste chegarem a **10**, perde-se o controle da personagem."),
    },
    "criacao": {
        "titulo": "Criação de Infectados",
        "paginas": "pág. 74-91",
        "texto": ("1 Nome · 2 Origens (Evento Marcante e Ocupação) · 3 Geração · 4 Propósitos (2 pessoais + 1 coletivo) · "
                  "5 Aptidões: **9 pontos nos Instintos** (mín. 1, máx. 3 cada) e **7 em Conhecimentos/Práticas** (máx. 2 cada) · "
                  "6 Cabo de Guerra (D 9/E 1) · 7 Saúde · 8 **7 pontos** para Características (ou melhorar Conhecimentos/Práticas a "
                  "2× o nível desejado) · 9 Equipamentos (fora do escopo deste bot)."),
    },
}
