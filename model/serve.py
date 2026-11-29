"""Foundry Local serving one Microsoft model (Phi-4-mini by default) over its OpenAI-compatible API.

The three agents share this one server. MODEL_CACHE holds the weights: the image bakes them in
(`--download-only` at build time), so a container starts without a 4.9 GB download.
"""

import os
import sys
import time

import foundry_local_sdk as fl

ALIAS = os.environ.get("PHI_MODEL", "phi-4-mini")
CACHE = os.environ.get("MODEL_CACHE", "/models")
PORT = int(os.environ.get("PORT", "5273"))


def manager() -> fl.FoundryLocalManager:
    cfg = fl.Configuration(
        app_name="maf-research-loop",
        model_cache_dir=CACHE,
        web=fl.Configuration.WebService(urls=f"http://0.0.0.0:{PORT}"),
    )
    fl.FoundryLocalManager.initialize(cfg)
    return fl.FoundryLocalManager.instance


def main() -> None:
    m = manager()
    model = m.get_catalog().get_model(ALIAS)
    t0 = time.time()
    model.download()
    print(f"model={model.id} download_s={time.time() - t0:.1f}", flush=True)
    if "--download-only" in sys.argv:
        return
    t0 = time.time()
    model.load()
    print(f"model={model.id} load_s={time.time() - t0:.1f}", flush=True)
    m.start_web_service()
    print(f"serving {model.id} at {m.urls}", flush=True)
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    main()
