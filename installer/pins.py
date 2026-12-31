"""Reviewed tool revisions and release integrity data."""
from pathlib import Path

MATT_REPOSITORY = "mattpocock/skills"
MATT_REVISION = "a4351dd7ce7ab86cc94a183efb05abaccbae2470"
MATT_VERSION = "1.3.2"
MATT_CACHE = "plugins/cache/mattpocock/mattpocock-skills"

CODEX_VERSION = "0.179.0"
GH_VERSION = "2.108.0"
GH_SECURITY_FIX_VERSION = "2.108.0"
CHROME_DEVTOOLS_VERSION = "1.17.0"
GRAPHIFY_VERSION_FILE = Path(__file__).resolve().parents[1] / "workflow/graphify-version.txt"

RTK_REPOSITORY = "rtk-ai/rtk"
RTK_VERSION = "1.4.0"
RTK_PREVIOUS_VERSIONS = ("1.3.0", "1.2.0")
# Target, published OSS archive SHA-256, extracted executable SHA-256 to release.
RTK_ASSETS = {
    ("Linux", "x86_64"): (
        "x86_64-unknown-linux-musl",
        "73a40ba6c7a1c4d2dc92f59976dfb043203e52d714d20efc906297a254a7a838",
        {
            "faf20ef02acf73d62a9201936423a556f02ca4735277d87bea4523dcbc76daf2": RTK_VERSION,
            "910c6656f8a6e1d06cf9c23d1722b38e2fa384b2e131daf7003723644c17464f": "1.3.0",
            "4625c86e6eab82911e25a340657450e9d45a3e992871580946e25e7a3f20bca7": "1.2.0",
        },
    ),
    ("Linux", "aarch64"): (
        "aarch64-unknown-linux-musl",
        "0e36be83aaffe3e7d035547b5c7bd496c27c9b1d0956353ed47fcae39f9f3f08",
        {
            "325b86dde226126c0accfa4730b7389affb2676c070f4244dd7b8e97415848a2": RTK_VERSION,
            "d1f2f3c23bc27fed4bd1cb22ff8e50ca084a0333075dfd717824ab909b92eede": "1.3.0",
            "d7f4c219d28ca1f4ec396a07f19b7c94c39e1aa1068b39f0b480243cd409dbdf": "1.2.0",
        },
    ),
    ("Darwin", "arm64"): (
        "aarch64-apple-darwin",
        "a8914701b8b7406924b48f2427e819c79fc6e0a56c7f4ef871301cf4fe1b56cc",
        {
            "38e4eaaddf0609656ad3c27f1d13f9c1e327925852b522d35c2aabc3a29c041d": RTK_VERSION,
            "8bb7c5b5c51f95a88195f0fd5480940ff917a3049331459c87651a61fcf0cf90": "1.3.0",
            "51302a3e288d567b9f12eded7b970bcbf4e2ec709332f42b4ca66ba0eb0d0d18": "1.2.0",
        },
    ),
    ("Darwin", "x86_64"): (
        "x86_64-apple-darwin",
        "30c5fb9f9a72008fc0b66788035157cce4d8ff27e8d48bc52ce135fdcc5a615e",
        {
            "9b2d6f56fbc59be8fb34dad5f5527158f26ac6d5065a0371228e51827f9a3d1d": RTK_VERSION,
            "a7f70fd0d8f06e265d5931744d56d02e6ab4fc9282febb0554a55d764e5ff8a3": "1.3.0",
            "d42e149e97c20cc004f9f2be415219ef9681f3173e45e599650490f6c515a59b": "1.2.0",
        },
    ),
}
