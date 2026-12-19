# Migrações
`database/models.py::SCHEMA` é a versão 1 (criada com `CREATE TABLE IF NOT EXISTS`).
Para alterar o esquema no futuro: adicione `NNN_descricao.sql` aqui e aumente
`SCHEMA_VERSION`; `database/connection.py` aplica, em ordem, os arquivos com
número maior que a versão gravada em `meta.schema_version`.
