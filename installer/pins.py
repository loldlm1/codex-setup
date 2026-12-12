"""Reviewed tool revisions and release integrity data."""
from pathlib import Path

MATT_REPOSITORY = "mattpocock/skills"
MATT_REVISION = "793bb190af8077b579b3d0e1b6dcfc5f41c21f6f"
MATT_VERSION = "1.3.2"
MATT_CACHE = "plugins/cache/mattpocock/mattpocock-skills"

CODEX_VERSION = "0.177.3"
GH_VERSION = "2.107.0"
GH_SECURITY_FIX_VERSION = "2.106.0"
CHROME_DEVTOOLS_VERSION = "1.16.0"
GRAPHIFY_VERSION_FILE = Path(__file__).resolve().parents[1] / "workflow/graphify-version.txt"

RTK_REPOSITORY = "rtk-ai/rtk"
RTK_VERSION = "1.3.0"
RTK_PREVIOUS_VERSION = "1.2.0"
# Target, published RTK v1.3.0 OSS archive SHA-256, extracted v1.3.0 and v1.2.0 binary SHA-256.
RTK_ASSETS = {
    ("Linux", "x86_64"): (
        "x86_64-unknown-linux-musl",
        "e24a74d05cc66fe7e4eaa31421198314bbb68ad434570141808c58ee2bf4035a",
        "910c6656f8a6e1d06cf9c23d1722b38e2fa384b2e131daf7003723644c17464f",
        "4625c86e6eab82911e25a340657450e9d45a3e992871580946e25e7a3f20bca7",
    ),
    ("Linux", "aarch64"): (
        "aarch64-unknown-linux-musl",
        "432098dc93120f5645c6e69c7b2b5bbd50f754fd0139fcac4faa35dcdd71b68e",
        "d1f2f3c23bc27fed4bd1cb22ff8e50ca084a0333075dfd717824ab909b92eede",
        "d7f4c219d28ca1f4ec396a07f19b7c94c39e1aa1068b39f0b480243cd409dbdf",
    ),
    ("Darwin", "arm64"): (
        "aarch64-apple-darwin",
        "a6c8188d84e0f412418748febb2fe9ae819bf79974d7822384b072a7f9de10fc",
        "8bb7c5b5c51f95a88195f0fd5480940ff917a3049331459c87651a61fcf0cf90",
        "51302a3e288d567b9f12eded7b970bcbf4e2ec709332f42b4ca66ba0eb0d0d18",
    ),
    ("Darwin", "x86_64"): (
        "x86_64-apple-darwin",
        "ba587b28643cdb883985b9546a8c919ca115f443c18d423549276f3211ae9fcb",
        "a7f70fd0d8f06e265d5931744d56d02e6ab4fc9282febb0554a55d764e5ff8a3",
        "d42e149e97c20cc004f9f2be415219ef9681f3173e45e599650490f6c515a59b",
    ),
}
