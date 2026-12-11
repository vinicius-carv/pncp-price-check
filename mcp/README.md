# pncp-price-mcp

Servidor MCP para os preços de referência de [pncp.vinicius-carv.com.br](https://pncp.vinicius-carv.com.br): permite que o seu agente de IA (Claude, Cursor, etc.) busque itens comuns de compras públicas e consulte a mediana, a faixa P25–P75 e as compras de origem no PNCP, para a pesquisa de preços da Lei 14.133 (art. 23).

O servidor lê os mesmos arquivos JSON públicos que o site usa e aplica a mesma busca e o mesmo cálculo. Ele não tem banco de dados, chave de API nem custo.

## Requisito

[uv](https://docs.astral.sh/uv/getting-started/installation/) instalado (ele fornece o comando `uvx`).

## Instalação

### Claude Code

```
claude mcp add pncp-precos -- uvx --from "git+https://github.com/vinicius-carv/pncp-price-check#subdirectory=mcp" pncp-price-mcp
```

### Claude Desktop, Cursor e outros clientes com configuração JSON

Adicione ao arquivo de configuração de MCP do cliente (Claude Desktop: Configurações → Desenvolvedor → Editar configuração; Cursor: `~/.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "pncp-precos": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/vinicius-carv/pncp-price-check#subdirectory=mcp", "pncp-price-mcp"]
    }
  }
}
```

Depois, reinicie o cliente.

## Ferramentas

| Ferramenta | O que faz |
|---|---|
| `search_items(query, limit=20)` | Busca grupos de itens por palavras (sem diferenciar acentos e maiúsculas), ordenados pelo número de compras. |
| `get_item_prices(item_id, uf=None, include_purchases=True)` | Mediana, faixa P25–P75 e período, nacional e, se informada, da UF; compras usadas e fora da faixa, com link para o PNCP. |
| `get_dataset_info()` | Data de geração e período coberto pelos dados. |

Exemplo de pergunta ao agente: *"Qual o preço de referência de caneta esferográfica azul em SP? Liste as 5 compras mais recentes com link."*

## Limitações

As mesmas do site: apenas itens comuns, dados de até uma semana atrás e agrupamentos que podem misturar itens. Confira sempre as compras de origem. Isto não é orientação jurídica.

## Desenvolvimento

```
cd mcp
uv run pytest
```

Para apontar para outra cópia do site (por exemplo, `python -m http.server 8000 -d site`), defina `PNCP_PRICE_BASE_URL=http://127.0.0.1:8000`.
