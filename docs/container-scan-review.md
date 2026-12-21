# Maraudarr container scan review

This assessment helps maintainers compare published Maraudarr images and review the temporary Compose exception. Results describe the immutable artifacts and database date below. Use the [security reporting policy](SECURITY.md) to report a vulnerability.

<a id="november-9-2026-published-image-check"></a>
<a id="november-13-2026-published-image-check"></a>

<a id="november-23-2026-published-image-check"></a>

<a id="november-29-2026-published-image-check"></a>

## December 3, 2026 published image check

Trivy 0.76.2 scanned every runtime manifest below with comprehensive detection, every severity, unfixed findings included, and an explicit empty ignore file. The database was updated at `2026-12-03 19:06:34 UTC`; scans used `--skip-db-update` and an in-memory cache. Each report confirms the requested architecture and ARMv7 variant.

- `latest`: version `3.2.2`, index `sha256:0b528b17ed43ce10d3a1613a786f9bed33b0c0a91865e19a7bb3ae5e5eeb4b33`, revision `a10205fe616a1a86cfa354fd42bccf61c6f8129b`.
- `edge`: index `sha256:479fdc79acff53b1e246530ba9b502c31f21ab9bbc2bba949d6215de5c23668b`, revision `8c214d1231008bd58c93dc66a42554c7e4613511`.

| Channel and platform | Runtime manifest |
| --- | --- |
| `latest`, `linux/amd64` | `sha256:b536b1bf2de217afcc6f8f28db370535ca4070e1cb6ba46501d43caba4a1bb4f` |
| `latest`, `linux/arm64` | `sha256:a86e9c6a84e2877e0db7f65c48b561db26841701cb7f7ce9e9adb6a2ea065f68` |
| `latest`, `linux/arm/v7` | `sha256:352fd2ef9e8526223dcbfb4c68771e3504c7db61833ec6b34eb8eb9731e950a8` |
| `edge`, `linux/amd64` | `sha256:c31dbebf4ec4145381b406d7c9f5af0b2fb6c7ede12ee6eee42dbbdcbfa5fcb0` |
| `edge`, `linux/arm64` | `sha256:55c73aca9950c6ffe52995935407aa5a060c211183e12b709f948b0f630c9f35` |
| `edge`, `linux/arm/v7` | `sha256:22eaccc5e18fee31680fc36ca1dfda2ea815ebb2c91e8330f7b98d7baa441ba0` |

On each supported platform, stable has **8 HIGH, 10 MEDIUM, 6 LOW, and 1 UNKNOWN** finding. Edge has **8 HIGH, 7 MEDIUM, 6 LOW, and 1 UNKNOWN**. Stable still carries three Expat findings fixed in edge. Both channels have 17 additional findings in BusyBox and OpenSSL, including seven HIGH findings that fail the publication gate. The totals count each affected package separately.

The candidate requires Alpine 3.24’s fixed [BusyBox packages](https://pkgs.alpinelinux.org/package/v3.24/main/x86_64/busybox) from `1.37.0-r32` and [OpenSSL libraries](https://pkgs.alpinelinux.org/package/v3.24/main/x86_64/libcrypto3) from `3.5.10-r0` in both image stages. All three candidate images clear those 17 findings and retain the five Compose findings below. Stable also requires the Expat update already present on edge.

| Advisory | Severity | Installed module | Upstream fixed version |
| --- | --- | --- | --- |
| [CVE-2026-78661 / GO-2026-6860](https://pkg.go.dev/vuln/GO-2026-6860) | HIGH | `golang.org/x/net v0.60.0` | `v0.62.0` |
| [CVE-2026-97045 / GO-2026-6866](https://pkg.go.dev/vuln/GO-2026-6866) | MEDIUM | `golang.org/x/net v0.60.0` | `v0.62.0` |
| CVE-2026-128085 | MEDIUM | `go.opentelemetry.io/otel/sdk` and `trace v1.46.0` | `v1.47.0` |
| [GO-2026-5932](https://pkg.go.dev/vuln/GO-2026-5932) | UNKNOWN | `golang.org/x/crypto v0.57.0` | `v0.58.1-0.20261009181718-2f1f834330b2` |

[Compose 5.8.1](https://github.com/docker/compose/releases/tag/v5.8.1) is the latest official release checked on December 3. All three donor binaries retain these module versions and five findings. The image uses Docker's official digest-pinned binary; no custom Go rebuild is maintained. A module fix existing upstream does not establish that Docker's published binary contains it.

<a id="november-8-2026-temporary-compose-exception"></a>
<a id="november-13-2026-temporary-compose-exception"></a>

<a id="november-23-2026-temporary-compose-exception"></a>

<a id="november-29-2026-temporary-compose-exception"></a>

<a id="december-3-2026-temporary-compose-exception"></a>

## December 5, 2026 temporary Compose exception

Docker still publishes [Compose 5.8.1](https://github.com/docker/compose/releases/tag/v5.8.1) as its latest stable release. On December 5, all three binaries exported from the pinned donor matched the SHA-256 hashes in the table below. The December 3 package and symbol results therefore apply to these exact binaries.

Trivy 0.77.0 scanned all three runtime manifests in each of two Maraudarr indexes with comprehensive detection, all severities, unfixed findings included, and an empty ignore file. The database was updated at `2026-12-05 01:01 UTC`. Stable `3.3.0` (index `sha256:867727bb93d00242f21e80fa78e4f973b50e153aafdbe24236fd14054a705987`) and edge at `f32ce8d` (index `sha256:f5779995af1c559abbdde7b40c28042bc29d06f4e4b549051acec254aaf48739`) each reported one HIGH, three MEDIUM, and one UNKNOWN finding per platform. All five entries come from Compose. The [Go advisory](https://pkg.go.dev/vuln/GO-2026-6860) lists the fix in x/net 0.62.0. The donor contains x/net 0.60.0.

This section is for maintainers reviewing the exact-path exception for `CVE-2026-78661`. The December 3 package and symbol assessment of Compose 5.8.1 finds no affected `golang.org/x/net/html` package or nested package on any supported architecture. The exception rests on absent affected code in these binaries; it does not declare the module fixed.

At the December 5 review, the [exception file](https://github.com/scottgigawatt/plundarr/blob/main/.trivyignore.yaml) contained only `CVE-2026-78661` at `usr/local/bin/docker-compose`, with owner `scottgigawatt`. The entry expires on **January 4, 2027 at 00:00 UTC**. Pull-request and publication scans enable `TRIVY_SHOW_SUPPRESSED`; raw audits use `--ignorefile /dev/null`. See the December 20 review below for the additional entries.

On December 9, 2026, Docker’s latest stable Compose release remained [5.8.1](https://github.com/docker/compose/releases/tag/v5.8.1). The published donor index and all three freshly extracted binary checksums matched the reviewed values below. Go build metadata reported x/net 0.60.0 on each platform. Symbol inspection recovered x/net symbols on all three and found zero symbols in `golang.org/x/net/html` or its nested packages. The [Go module fix](https://pkg.go.dev/vuln/GO-2026-6860) remains available in x/net 0.62.0, and Docker has yet to publish a stable Compose donor with that version.

The December 9 Trivy 0.77.0 audit used the 13:20 UTC database and scanned each published Maraudarr 3.6.0 and edge runtime manifest with all severities and no ignore file. Each platform and channel had five HIGH, 23 MEDIUM, four LOW, and nine UNKNOWN entries. Four HIGH entries share CVE-2026-115791 across Alpine’s Python 3.14.10-r1 packages. A fresh build updates those packages from Alpine 3.25; the [Python 3.14.11 changelog](https://docs.python.org/3.14/whatsnew/changelog.html#python-3-14-11-final) records the fix. The fifth HIGH entry is the Compose finding above.

### Verify the reviewed binary

The donor index is `docker/compose-bin:v5.8.1@sha256:37ba7d58d1177e10aa5a1bd0053aab6b8c4e09f20f24f5f27b5684bd430164cb`. Buildx exported each architecture's binary from its immutable manifest. SHA-256 checks identify the exported files; Go build metadata confirms Go 1.27.4, the requested architecture, and the module versions above. No extracted binary was executed.

| Platform | Donor runtime manifest | Binary SHA-256 |
| --- | --- | --- |
| `linux/amd64` | `sha256:096fa87c888889881653c5afb2064c4247b4275cf815f28a539b274c696ca12b` | `cf2713394ca63900da5d00e0be12045634cea93a504e1ab2f2ae24eed7f2d359` |
| `linux/arm64` | `sha256:666af0d13847241ae602116d0c41eb9ef1fbda0243d0f7609cccfc88de2c382c` | `e169103deb35aa6633a78eca0a2a0658275d573dd689a33c839c71badfa00cce` |
| `linux/arm/v7` | `sha256:e058855c68add8d7d81be547e3ff2e5b89e38b6c53603c152bb8993e73e9a3f5` | `33e4ffe998e3aee4bedeac7d1a4546c8937ecf9d87aa377860efd1591c19245f` |

Go 1.27.4 and `govulncheck v1.9.0` recovered symbols successfully through both `go tool nm` and `govulncheck -mode=extract`. Nonzero x/net symbol counts provide a positive control; both methods found zero affected HTML package symbols.

| Platform | Recovered Go symbols | x/net symbols | HTML package symbols |
| --- | --- | --- | --- |
| `linux/amd64` | 36,709 | 383 | 0 |
| `linux/arm64` | 36,637 | 382 | 0 |
| `linux/arm/v7` | 36,634 | 383 | 0 |

To reproduce, install Go 1.27.4, `govulncheck v1.9.0`, and `jq`. Export one manifest's binary into a disposable directory, verify its hash above, and set `COMPOSE_BINARY` to its local path. These commands inspect the binary without executing it:

```sh
go version -m "${COMPOSE_BINARY}"
go tool nm "${COMPOSE_BINARY}" > compose-symbols.txt
govulncheck -mode=extract "${COMPOSE_BINARY}" > compose-symbols.jsonl
govulncheck -mode=binary -scan=symbol -json "${COMPOSE_BINARY}" > compose-vulnerabilities.json
jq -s -e '.[1].pkgSymbols as $symbols | ($symbols | length > 0) and any($symbols[]; (.pkg // "") | startswith("golang.org/x/net/")) and all($symbols[]; (.pkg != "golang.org/x/net/html") and ((.pkg // "") | startswith("golang.org/x/net/html/") | not))' compose-symbols.jsonl
```

The final command must succeed. Retain module-level findings even when affected package symbols are absent. These results do not assess the reachability of unrelated advisories.

### Check filtering and expiry

The December 5 unfiltered candidate scan retained one HIGH, three MEDIUM, and one UNKNOWN finding. The fixed HIGH/CRITICAL gate applied only the exact-path CVE-2026-78661 entry in that review. Passing the gate does not mean an unfiltered scan is clean. The policy and [rejection fixtures](https://github.com/scottgigawatt/plundarr/blob/main/test/helpers/test-compose-exception-policy.sh) reject changes to the reviewed donor, advisory, path, expiry, or entry count. Trivy enforces the UTC expiry.

1. Before January 4, check whether an official donor contains x/net 0.62.0 or later. Inspect its actual binaries and scan every supported platform.
2. Remove or reassess the exception if the donor changes, affected HTML code appears, or a compatible official fix becomes available. Do not extend it solely to pass CI.
3. When removing the exception, remove `.trivyignore.yaml`, its workflow settings and path filter, the dedicated guard, rejection fixtures, their workflow-helper calls, and the pre-commit hook together.
4. Run `make test-workflows`, `pre-commit run --all-files`, `make docs`, and the unfiltered image gate before accepting removal.

## Runtime and toolchain boundaries

The [production Dockerfile](https://github.com/scottgigawatt/plundarr/blob/main/docker/Dockerfile) pins Alpine 3.25 by digest, refreshes its packages during the build, and installs exact, hash-verified application dependencies. Development checkers, installed pip, and installed setuptools stay outside the application environment. Supported launch paths disable container networking and drop all optional capabilities; those controls do not remove module-level findings.

The December 3 arm64 candidate contained Alpine's package-owned `pip-26.2.2-py3-none-any.whl` bootstrap archive, SHA-256 `fd7f4dfa8190e014013b9f08f3e973f4e4c26ffd179a204895533a7254813a70`. It vendors msgpack 1.1.2, urllib3 2.7.0, and setuptools 70.3.0. Generation does not install or use it. A separate scan of the wheel’s vendored package list with the same database reports five HIGH, two MEDIUM, and one LOW finding: msgpack has two HIGH; setuptools has one HIGH, one MEDIUM, and one LOW; urllib3 has two HIGH and one MEDIUM. These are version-level findings, without a code-reachability assessment. Whole-image totals exclude these nested results. A newer pip wheel does not replace Alpine's package-owned archive automatically.

## Scan an immutable artifact

Use an empty ignore file and repeat for every supported architecture. Replace `IMAGE-DIGEST` with an immutable runtime manifest from the table:

```sh
trivy image --ignorefile /dev/null --image-src remote --detection-priority comprehensive --scanners vuln --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL --ignore-unfixed=false ghcr.io/scottgigawatt/maraudarr@sha256:IMAGE-DIGEST
```

For an offline OCI scan, select exactly one runtime descriptor in the layout's `index.json` and retain its verified blobs. With Trivy 0.76.2, `--platform` did not select a different manifest from a multi-platform `--input` layout. Confirm `Metadata.ImageConfig.architecture` and `variant` in every report.

Main builds publish `edge`; version releases publish stable aliases. These dated results do not describe future moving tags, third-party stack images, or live service health. Use the [generator revision guide](development/maraudarr/index.md#choose-the-generator-revision) to select source-built dependencies for this checkout.

## December 20, 2026 temporary Compose residual risk

The [unfiltered-by-these-IDs PR scan](https://github.com/scottgigawatt/plundarr/actions/runs/50690283544/job/156415737002) on the BusyBox and SQLite update reported eight additional HIGH rows for six unique CVEs in `/usr/local/bin/docker-compose`. CVE-2026-97044 and CVE-2026-97047 were reported in both the Go standard library and x/net; CVE-2026-97048, CVE-2026-97049, CVE-2026-97050, and CVE-2026-97053 were reported in the standard library. This is the CI fixable HIGH/CRITICAL gate, not a new whole-image scan on every architecture.

The exact official stable index reviewed above still ships Go 1.27.4 and x/net 0.60.0 on amd64, arm64 and ARMv7. Docker's inspected edge index `sha256:142dc6d38b9aed389ff8f9ad160e7c0f9acc2f087cb30cbfd3f7b7d115cb8129` has Go 1.27.5 but still has x/net 0.60.0. No compatible published official donor with both fixes was verified. The required floors for a new donor are Go 1.27.5 (or the applicable upstream patch release) and x/net 0.64.0.

These six entries represent temporary residual risk, not absence of affected code or a clean scan. Keep the Compose binary limited to generation and validation of trusted project inputs in the interim. The entries apply only to the reviewed Maraudarr binary path and expire on **January 4, 2027 at 00:00 UTC**. The separate CVE-2026-78661 absence-of-code review is unchanged. CI continues to show suppressed rows; use `--ignorefile /dev/null` for a raw audit. The maintainer accepted this residual risk through the stated expiry. Remove the exceptions as soon as a compatible fixed donor passes the raw gate on all three platforms. A renewal requires a fresh review.

The December 20 Trivy 0.77.0 review used the 19:07 UTC vulnerability database, comprehensive detection, all severities, unfixed findings, and an empty ignore file. Stable 3.7.0 (index `sha256:beaccb8703691be773e3044e445849c1dfe87381d082eb98ddad9601651442b5`) reported 4 HIGH, 6 MEDIUM, and 3 LOW Alpine package findings plus 9 HIGH, 3 MEDIUM, and 1 UNKNOWN Compose findings on each supported platform. The updated edge image (index `sha256:9ef409f8dd9f45030b60e6683ca965ff6cc359f882099587fd4cf11de5f11792`, revision `cb1a78cca2452011a88758a9cf0254bbb8b8cb41`) clears all 13 Alpine package findings and retains the 13 Compose findings per platform. The fixed HIGH/CRITICAL gate reports seven suppressed advisory IDs and zero active findings on all three architectures.
