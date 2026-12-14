# llm-price-feeds

Atom feeds of LLM API price changes, one per provider: every price cut or rise, every newly listed model and every removal in the public [llm-prices](https://github.com/Mattbusel/llm-prices) table. Subscribe in any feed reader, Slack, Feedly or Zapier.

- All providers: https://tools.tensorust.com/feeds/llm-prices/all.atom
- One provider: `https://tools.tensorust.com/feeds/llm-prices/<provider>.atom` (openai, anthropic, google, mistral, deepseek, xai, groq, together, fireworks, cohere, perplexity, bedrock, openrouter)
- Browse: https://tools.tensorust.com/llm-price-changes

Rebuilt every six hours on the `data` branch (`changes.json` plus one `.atom` per provider).

The public table refreshes when providers publish. [llm-prices Pro](https://prices.tensorust.com/?channel=llm-price-feeds&utm_source=llm-price-feeds) checks every price hourly and sends a signed webhook the moment a model you use changes price, with full history.

MIT licence.
