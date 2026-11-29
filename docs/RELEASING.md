# Maintainer release checklist

Early `0.x` releases are previews. The Windows release workflow creates a draft,
uploads validated assets and only then publishes it as a prerelease. GitHub also
provides the source archives automatically.

1. Update `src/diahub_rgb/__init__.py`, `pyproject.toml` and
   `packaging/windows-version-info.txt` to the same version.
2. Update `CHANGELOG.md`, validation notes and screenshots where relevant.
3. Add English notes at `docs/releases/vVERSION.md`, including installation,
   hardware support, limitations and the verification actually performed.
4. Review source, screenshots, staged files and bundle contents for secrets or
   patient data. Runtime files and build outputs must stay out of Git.
5. Run tests, Ruff and a frozen-app smoke test. Record physical testing separately
   using [MANUAL_TEST.md](MANUAL_TEST.md) if hardware behavior changed.
6. Push the reviewed commit to `main` and wait for Windows CI on Python 3.10 and 3.12.
7. Create and push an annotated version tag:

   ```powershell
   git tag -a v0.1.0 -m "Release v0.1.0"
   git push origin v0.1.0
   ```

8. Watch **Windows release** in Actions. It tests both Python versions, verifies the
   tag/version match, builds on Windows x64 with Python 3.12, smoke-tests the EXE,
   bundles notices, and creates the ZIP and `SHA256SUMS.txt`.
9. Check the published assets and digest. Perform a clean-machine acceptance test
   before describing the release as verified on that machine.

Never bypass failed checks or describe mock results as physical evidence. A failed
publish may leave a draft, which can be resumed by rerunning the failed workflow.
Use a new version to correct an already published release; keep published tags
and release assets stable.

## Local packaging

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
.\.venv\Scripts\python.exe scripts\smoke_test.py dist\DiaHub-RGB-Alert\DiaHub-RGB-Alert.exe
.\.venv\Scripts\python.exe scripts\package_release.py --output-dir artifacts
```

When the regular application is open, use `-OutputDirectory build\release-dist`
for a staging build, and pass that application directory to the packaging script
with `--dist-dir`. Do not distribute the intermediate EXE from `build` alone.
