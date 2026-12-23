# Under Load viewer

The entire Vite app lives here. The production build only needs this directory, Node.js 24 and npm. All fonts, icons and measurements ship with the app. There are no service accounts, environment variables, API servers or database dependencies.

## Deploy on Vercel

Import `sundaram2021/under-load` and choose **viewer** as the project's Root Directory. Vercel reads `vercel.json` here. The preset is Vite, install runs `npm ci`, build runs `npm run build` and the output directory is `dist`. The app does not require access to files outside the root directory.

## Run locally

```sh
npm ci
npm run dev
npm run build
npm run preview
```

The viewer reads static snapshots from `src/data/`. Every download on the Method page contains the original JSON. To publish new measurements, run `python3 -m bench.sync_viewer` from the repository root after reviewing the result files. Commit the updated snapshots alongside the results. `python3 -m bench.sync_viewer --check` checks each file byte for byte.
