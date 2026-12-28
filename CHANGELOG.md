## [1.14.1](https://github.com/stevendejongnl/generate-playlist/compare/v1.14.0...v1.14.1) (2026-12-28)

### Bug Fixes

* show plays without a known track length in the play log ([04869a6](https://github.com/stevendejongnl/generate-playlist/commit/04869a600571dcdcb897b97fbce6a6b487af78ce))

## [1.14.0](https://github.com/stevendejongnl/generate-playlist/compare/v1.13.0...v1.14.0) (2026-12-28)

### Features

* backfill play history from a Spotify extended streaming history export ([e8060a1](https://github.com/stevendejongnl/generate-playlist/commit/e8060a14b83fb64a6a71ad45ec609443be175e8e))

## [1.13.0](https://github.com/stevendejongnl/generate-playlist/compare/v1.12.0...v1.13.0) (2026-12-23)

### Features

* show and log all times in Europe/Amsterdam, 24 hour ([60e27e9](https://github.com/stevendejongnl/generate-playlist/commit/60e27e9a51e9152897377da22d1407180d1eeb66))

## [1.12.0](https://github.com/stevendejongnl/generate-playlist/compare/v1.11.0...v1.12.0) (2026-12-23)

### Features

* sync play history in the background ([47ce69f](https://github.com/stevendejongnl/generate-playlist/commit/47ce69f071da3afc848a11173198a1020118a483))

## [1.11.0](https://github.com/stevendejongnl/generate-playlist/compare/v1.10.1...v1.11.0) (2026-12-23)

### Features

* show one filterable play log on the Skipped Tracks page ([a3b3274](https://github.com/stevendejongnl/generate-playlist/commit/a3b3274a8aa891d05a816080832fa51f97ac98ce))

## [1.10.1](https://github.com/stevendejongnl/generate-playlist/compare/v1.10.0...v1.10.1) (2026-12-23)

### Bug Fixes

* load play history after the sync on the Skips page ([b5d206a](https://github.com/stevendejongnl/generate-playlist/commit/b5d206a4fedfe26974f4e266294c6dc1fd10bb2a))

## [1.10.0](https://github.com/stevendejongnl/generate-playlist/compare/v1.9.3...v1.10.0) (2026-12-22)

### Features

* build discovery on artist top tracks ([e8b9e03](https://github.com/stevendejongnl/generate-playlist/commit/e8b9e036ac1e50d322168c0a7ea96e7d5dac1db1))

## [1.9.3](https://github.com/stevendejongnl/generate-playlist/compare/v1.9.2...v1.9.3) (2026-12-22)

### Bug Fixes

* make the Block button on the Skips page work ([da78040](https://github.com/stevendejongnl/generate-playlist/commit/da7804017574d03fc083a497023968dd088161f1)), closes [#blacklist-count](https://github.com/stevendejongnl/generate-playlist/issues/blacklist-count)

## [1.9.2](https://github.com/stevendejongnl/generate-playlist/compare/v1.9.1...v1.9.2) (2026-12-22)

### Bug Fixes

* show track names on the Skips page for old plays ([22f2ca3](https://github.com/stevendejongnl/generate-playlist/commit/22f2ca32bd9d150a300fa85fe4b45558ad6370cd))

## [1.9.1](https://github.com/stevendejongnl/generate-playlist/compare/v1.9.0...v1.9.1) (2026-12-22)

### Bug Fixes

* run database migrations at startup ([895a2f7](https://github.com/stevendejongnl/generate-playlist/commit/895a2f7bd2300435e38ae07ee321f5cdb53816b5))

## [1.9.0](https://github.com/stevendejongnl/generate-playlist/compare/v1.8.0...v1.9.0) (2026-12-22)

### Features

* make the home page the generator and explain how the mix is built ([5615f9d](https://github.com/stevendejongnl/generate-playlist/commit/5615f9dd6b25f4d86cf9a1b53259a122a7fa20fc))

## [1.8.0](https://github.com/stevendejongnl/generate-playlist/compare/v1.7.2...v1.8.0) (2026-08-28)

### Features

* collapse nav into a hamburger menu on mobile ([794fcf1](https://github.com/stevendejongnl/generate-playlist/commit/794fcf146b60dc2569f289a10df6f001b82236a6))

## [1.7.2](https://github.com/stevendejongnl/generate-playlist/compare/v1.7.1...v1.7.2) (2026-08-28)

### Bug Fixes

* push exactly what was previewed, add History to nav ([e587373](https://github.com/stevendejongnl/generate-playlist/commit/e587373f8fbc8548c3882810ba10a40a0e5e1ecf))

## [1.7.1](https://github.com/stevendejongnl/generate-playlist/compare/v1.7.0...v1.7.1) (2026-08-28)

### Bug Fixes

* mobile layout overflow and unresponsive two-column grids ([ed2471c](https://github.com/stevendejongnl/generate-playlist/commit/ed2471cfad35eb3b8abab4d6d5fb821e8934a2d6))

## [1.7.0](https://github.com/stevendejongnl/generate-playlist/compare/v1.6.3...v1.7.0) (2026-08-28)

### Features

* add installable PWA support (manifest + service worker) ([56b13d0](https://github.com/stevendejongnl/generate-playlist/commit/56b13d00356a0905071ff4b9e82e87817aa5e076))

## [1.6.3](https://github.com/stevendejongnl/generate-playlist/compare/v1.6.2...v1.6.3) (2026-04-16)

### Bug Fixes

* remove deep sync buttons — Spotify only keeps ~50 plays, accumulate over visits instead ([6174595](https://github.com/stevendejongnl/generate-playlist/commit/6174595837273292915c75be9c9ecb4573450c84))

## [1.6.2](https://github.com/stevendejongnl/generate-playlist/compare/v1.6.1...v1.6.2) (2026-04-16)

### Bug Fixes

* improve play history pagination with debug logging and relaxed early-stop ([226bc44](https://github.com/stevendejongnl/generate-playlist/commit/226bc44302b31a4fc17ec1e77ebe52403fbeb83a))

## [1.6.1](https://github.com/stevendejongnl/generate-playlist/compare/v1.6.0...v1.6.1) (2026-04-16)

### Bug Fixes

* play history pagination — use oldest played_at as cursor for next page ([41c50d0](https://github.com/stevendejongnl/generate-playlist/commit/41c50d02e9a336982482c7a3e44d901fd3f256d9))

## [1.6.0](https://github.com/stevendejongnl/generate-playlist/compare/v1.5.0...v1.6.0) (2026-04-16)

### Features

* persistent play history with track cache, accumulates over time with deep sync ([f01bcc5](https://github.com/stevendejongnl/generate-playlist/commit/f01bcc5ee1a7fbc0b096e75d7524d56705dde70a))

## [1.5.0](https://github.com/stevendejongnl/generate-playlist/compare/v1.4.2...v1.5.0) (2026-04-16)

### Features

* skip detection based on actual play duration from Spotify history ([b55bc3f](https://github.com/stevendejongnl/generate-playlist/commit/b55bc3f95050dee6d63adb089bdbf2a908efade6))

## [1.4.2](https://github.com/stevendejongnl/generate-playlist/compare/v1.4.1...v1.4.2) (2026-04-16)

### Bug Fixes

* cover image preview/upload flow — cache preview, compress for Spotify, return HTML ([b85b505](https://github.com/stevendejongnl/generate-playlist/commit/b85b505672096ab5a1ea8222b42f994e9212f239))

## [1.4.1](https://github.com/stevendejongnl/generate-playlist/compare/v1.4.0...v1.4.1) (2026-04-16)

### Bug Fixes

* add loading states to all HTMX interactions and fix AI cover upload ([491fd0f](https://github.com/stevendejongnl/generate-playlist/commit/491fd0f013f060a80f6cadb24b044fdd399a7c67))

## [1.4.0](https://github.com/stevendejongnl/generate-playlist/compare/v1.3.1...v1.4.0) (2026-04-16)

### Features

* add skipped tracks detection with play history and one-click blacklist ([89e0ee0](https://github.com/stevendejongnl/generate-playlist/commit/89e0ee0e04b1b8bdaaabb09c09707a87457738e5))

## [1.3.1](https://github.com/stevendejongnl/generate-playlist/compare/v1.3.0...v1.3.1) (2026-04-16)

### Bug Fixes

* equal two-column grid and wider container for browse layout ([ed9b407](https://github.com/stevendejongnl/generate-playlist/commit/ed9b4076760c28489941024f4fce9d772f6dbbeb))

## [1.3.0](https://github.com/stevendejongnl/generate-playlist/compare/v1.2.0...v1.3.0) (2026-04-16)

### Features

* add glassmorphism theme with backdrop-blur and ambient glow ([dcfea98](https://github.com/stevendejongnl/generate-playlist/commit/dcfea98eaf541fb26c6d45687d402de60ba8f633))

## [1.2.0](https://github.com/stevendejongnl/generate-playlist/compare/v1.1.3...v1.2.0) (2026-04-16)

### Features

* replace manual ID inputs with smart Spotify browse panels ([2b4af68](https://github.com/stevendejongnl/generate-playlist/commit/2b4af6836326cc99f02037712db1a974b388b588))

## [1.1.3](https://github.com/stevendejongnl/generate-playlist/compare/v1.1.2...v1.1.3) (2026-04-16)

### Bug Fixes

* add version cache-busting to static asset URLs ([08d3cd3](https://github.com/stevendejongnl/generate-playlist/commit/08d3cd3c7530469ac805f135439534cf790f30a5))

## [1.1.2](https://github.com/stevendejongnl/generate-playlist/compare/v1.1.1...v1.1.2) (2026-04-16)

### Bug Fixes

* add imagePullPolicy Always and fix landing page styles ([93737ef](https://github.com/stevendejongnl/generate-playlist/commit/93737ef6c02a04ead9b643383a3c344011d424ed))

## [1.1.1](https://github.com/stevendejongnl/generate-playlist/compare/v1.1.0...v1.1.1) (2026-04-16)

### Bug Fixes

* landing page layout and button styling ([088671a](https://github.com/stevendejongnl/generate-playlist/commit/088671ab1ba61be984e822c6bd8ff48003d856a6))

## [1.1.0](https://github.com/stevendejongnl/generate-playlist/compare/v1.0.0...v1.1.0) (2026-04-16)

### Features

* rebuild as multi-user app with Spotify OAuth, SQLite, HTMX, and TypeScript ([3b3be5d](https://github.com/stevendejongnl/generate-playlist/commit/3b3be5de0241a3de4a89b9593097296a81f944a1))

### Bug Fixes

* regenerate package-lock.json for CI compatibility ([16417a2](https://github.com/stevendejongnl/generate-playlist/commit/16417a22ad776423ab86fe330fe326389e754a7b))
* use standard storage class for K8s PVC ([21e8921](https://github.com/stevendejongnl/generate-playlist/commit/21e8921b08b610926c0ba3259849702b006022a0))

### Documentation

* update README with V2 features and add .env.example ([0b68b9c](https://github.com/stevendejongnl/generate-playlist/commit/0b68b9c475294304fd92a371b73cc6ace05ec47b))

## 1.0.0 (2026-03-22)

### Features

* add playlist management UI and migrate to FastAPI ([7e9ff18](https://github.com/stevendejongnl/generate-playlist/commit/7e9ff18f5dcef4eb86605f6ef0f4a92baf67905e))

### Bug Fixes

* correct repositoryUrl in .releaserc.json ([f20fa41](https://github.com/stevendejongnl/generate-playlist/commit/f20fa413e905cc30ca1da9147cccde6c245cd172))
