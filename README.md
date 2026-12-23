# ScrapingRabbit plugin for Dify

Public web data for [Dify](https://dify.ai) agents and workflows, from the [ScrapingRabbit](https://scrapingrabbit.com) API. It has 194 tools in version 0.4.1:

- **Video:** YouTube, TikTok and X transcripts, YouTube search, search suggestions, transcript languages, frames, dislikes, sponsor segments, comments and replies, tags, channels, channel videos, playlists, posts and search, community posts, hashtags, trending Shorts and banners.
- **Social:** Instagram, TikTok and Snapchat profiles and highlights, Instagram posts, reels, comments, hashtags and places, Facebook pages, video transcripts and Marketplace, LinkedIn profiles, companies, jobs and posts, username checks, TikTok and Instagram engagement rates.
- **Ads:** the Facebook and LinkedIn ad libraries.
- **Shopping and apps:** Amazon and Walmart product search and keyword ideas, Amazon best sellers and offers, Walmart product details and reviews, App Store search, app details and reviews.
- **Search:** Google News, Google Maps businesses, places, reviews and photos, Google Trends, Google autocomplete.
- **More Google:** Flights, Hotels, Patents, Scholar author profiles, Finance quotes, Ads Transparency, and Play Store search, apps and reviews.
- **Music, video and social, newer sources:** Spotify, SoundCloud and Apple Music, Twitch, Rumble and Kwai, Pinterest, Bluesky, Telegram, Weibo, Cosmos, Threads, X profiles and posts, link-in-bio pages, and more from TikTok (comments, hashtags, playlists, live, ads).
- **Listings, finance and research:** Airbnb, Home Depot, AutoScout24, Idealista, OLX, Kleinanzeigen and Vinted, Yelp businesses and reviews, Shopify stores, Yahoo Finance quotes and charts, economic calendars, GitHub trending and contributions, research papers and authors.
- **SEO and email:** domain authority, website traffic, Similarweb data, domain age, email verification, and your credit balance.

Each tool returns the API's JSON, both as text for the model and as a JSON output that workflows can read.

## Setup

1. Install the plugin from the [Dify Marketplace](https://marketplace.dify.ai/plugin/scrapingrabbit/scrapingrabbit). If you cannot use the Marketplace, install the file from this repo's [releases](https://github.com/scrapingrabbit/dify-plugin-scrapingrabbit/releases) (Plugins > Install from local package file).
   Two limits when you install the file from the releases:
   - **Self-hosted Dify** refuses it by default, because the file is not signed. Your Dify admin can sign it with your own key and add the public key to Dify's plugin daemon: see [Dify's docs](https://docs.dify.ai/en/develop-plugin/publishing/standards/third-party-signature-verification).
   - **Dify Cloud** installs files only on the Professional and Team plans: see [Dify's docs](https://docs.dify.ai/en/develop-plugin/publishing/marketplace-listing/release-by-file).
2. Get an API key at [scrapingrabbit.com/login](https://scrapingrabbit.com/login). New accounts get 1,000 free credits, no card needed.
3. In Dify, open Tools > ScrapingRabbit > Authorize and paste the key. Dify checks it with a free call.

**Connection:** when it runs, the plugin needs outgoing HTTPS to `api.scrapingrabbit.com` only. Slow calls can take about 70 seconds.

## Use

- **Agent:** add the tools you need (for example YouTube Transcript and YouTube Comments) and ask "Summarise this video and what commenters think: <link>".
- **Workflow:** add a tool node and map its input from a previous node; read fields from the node's `json` output.

You pay only for successful calls. Failed calls are free, and so is a 404 (not found). A successful call with an empty result, such as a profile without posts, is charged like any other. See [scrapingrabbit.com/pricing](https://scrapingrabbit.com/pricing) for credits per call. When the API refuses a call (bad link, private profile, no captions), the tool reports the reason and says that failed calls are not charged. Text output is capped at 60,000 characters, with a note when it is cut.

## Privacy

See [PRIVACY.md](PRIVACY.md). The plugin sends tool inputs and your key to api.scrapingrabbit.com only.

## Support

- Source: https://github.com/scrapingrabbit/dify-plugin-scrapingrabbit
- Issues: https://github.com/scrapingrabbit/dify-plugin-scrapingrabbit/issues
- Email: hello@scrapingrabbit.com

## Develop

The tool files (194 tools in version 0.4.1) are generated from the [`scrapingrabbit`](https://pypi.org/project/scrapingrabbit/) SDK's endpoint list:

```bash
pip install -r requirements-dev.txt   # pins the SDK version the tool files come from
python scripts/generate.py   # rewrites tools/ and the provider's tool list
pytest                       # validates every file with Dify's own models and loader, and runs tools against a fake API
```

CI packages the plugin with Dify's CLI on every push. Pushing a tag that matches `version` in manifest.yaml (for example `v0.0.1`) attaches the `.difypkg` to a GitHub release.

## License

MIT
