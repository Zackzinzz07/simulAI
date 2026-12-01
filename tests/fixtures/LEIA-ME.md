# Fixtures de teste

Os testes de parser (`test_parser_pci.py`, `test_coletor_pci.py`, `test_parser_cebraspe.py`, `test_coletar_cebraspe.py`) foram escritos contra provas reais e páginas salvas de sites de terceiros. Esse material não é distribuído aqui. Sem ele, esses testes são pulados (veja `tests/conftest.py`).

Para rodar os testes na sua máquina, coloque nesta pasta os arquivos que eles esperam:

- `pagina_pci.html`
- `cebraspe_com_justificativa.pdf`
- `cebraspe_duas_colunas.pdf`
- `cebraspe_gabarito.pdf`
- `cebraspe_caderno_simples.pdf`

O `.gitignore` impede que eles entrem no git.

**Contribuição útil:** fixtures sintéticas, ou seja, HTML e PDF montados à mão com a mesma estrutura das páginas e provas reais, mas com texto inventado. Com elas, esses testes voltam a rodar para todo mundo.
