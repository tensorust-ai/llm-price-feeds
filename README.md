# llm-price-feeds

Atom feeds of LLM API price observations by provider. Subscribe through a feed reader, Slack, Feedly or Zapier. Snapshot comparisons report net differences between public catalogs. Observation dates do not establish when a provider changed its rates. Use the full change log for event-level analysis.

- All providers: https://tools.tensorust.com/feeds/llm-prices/all.atom
- One provider: `https://tools.tensorust.com/feeds/llm-prices/<provider>.atom` (openai, anthropic, google, mistral, deepseek, xai, groq, together, fireworks, cohere, perplexity, bedrock, openrouter, vertex)
- Browse: https://tools.tensorust.com/llm-price-changes

Mirrored every six hours from the [public snapshot feed](https://tools.tensorust.com/feeds/llm-prices/changes.json) to the `data` branch for existing dashboards and subscribers (`changes.json` plus one `.atom` per provider).

The public table refreshes when providers publish. [llm-prices Pro](https://prices.tensorust.com/?channel=llm-price-feeds&utm_source=llm-price-feeds) checks every price hourly and sends a signed webhook the moment a model you use changes price, with full history.

MIT licence.
