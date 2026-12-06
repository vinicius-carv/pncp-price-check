# Revisão dos rótulos (dono do projeto)

Arquivo: `eval/labels.csv` (283 linhas, 4 categorias). Regras de rotulagem: `eval/guidelines.md`.

## Como revisar
1. Abra `labels.csv` em uma planilha (UTF-8, separador vírgula).
2. Ordene por `gold_group` (ou por `category`, depois `gold_group`).
3. Para cada grupo, confirme que todas as linhas são o "mesmo item" (um comprador aceitaria qualquer uma contra a mesma especificação). Leia a coluna `description` completa, pois muitas têm texto longo no final.
4. Corrija o `gold_group` onde discordar: para juntar grupos, use o mesmo slug; para separar, use um slug novo. Slugs só precisam ser consistentes entre si.
5. Confira também a coluna `in_scope` (`sim`/`nao`): `nao` = falso positivo do pipeline (produto diferente que só casou uma palavra-chave) ou variante especializada; corrija se discordar. 72 linhas estão como `nao`.
6. Marque linhas duvidosas (por exemplo, coluna extra `duvida`), mas não mude as outras colunas.
7. Devolva o arquivo; depois disso ele é congelado (`eval: freeze owner-reviewed labels`).

## Linhas em que tive menos certeza 
Referência: pela descrição e pelo grupo atribuído.
1. `caneta-esferografica-azul-media`: as três linhas azul média (corpo sextavado) são o mesmo item, mas fina vs média pode não importar para o comprador.
2. Fitas `fita-transparente-45x45` vs `fita-transparente-48x50` vs `fita-transparente-50x50`: separei por largura exata; talvez 45/48 sejam aceitáveis entre si. A fita crepe 18 sem comprimento foi assumida como 18x50.
3. Apontadores `apontador-escolar-acrilico` (sem menção a depósito) vs `apontador-com-deposito`.
4. Lápis "carvão fusain" com texto final de "grafite jumbo HB" (`lapis-grafite-jumbo-triangular-hb`): cabeçalho e texto livre se contradizem.
5. Papéis A4: duas linhas com cabeçalho "Papel Vegetal" e "Para Impressão Reciclado 120 g" mas texto final "sulfite 75 g" foram agrupadas em `papel-a4-branco-75g`; a linha couché 120 g (`papel-a4-couche-120g`) tem texto final "A4 branco resma 500 folhas".
6. Café: tipo "único" (não especificado) agrupado com tradicional (`cafe-torrado-moido-tradicional`).
7. Álcool gel 70 % e 75 % juntos; álcool 92,6-93,8 INPM junto com 92,8 INPM.
8. Desinfetantes: separei por princípio ativo e concentração; as linhas "quat com aroma" (169, 180) não informam a concentração.
9. Detergentes: enzimático "para automação" separado do comum; ácido (alumínio) junto com o ácido sulfônico/fluorídico.
10. Headsets `headset-monoauricular-rj9` (três linhas de telefonia, só uma cita RJ9); mouse vertical ergonômico (`mouse-bluetooth-sem-fio`, cabeçalho "padrão" mas texto final "vertical").

Também vale checar: copos de 180 ml e 200 ml (separados), papel higiênico 300 m (rolão, agrupado mesmo sem informar folhas) e toners (todos únicos, sem duplicatas na amostra).
