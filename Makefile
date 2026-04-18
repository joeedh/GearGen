.PHONY: test test-core test-blender test-freecad verify

# Default: run every test runner available in the container.
test: test-core test-blender test-freecad

# CAD-agnostic core tests (always available).
test-core:
	python3 -m pytest tests/test_core.py -v

# Headless Blender smoke test. Requires blender in PATH.
test-blender:
	blender --background --python tests/blender_smoke.py

# Headless FreeCAD smoke test. Requires FreeCADCmd (or freecadcmd) in PATH.
test-freecad:
	@if command -v FreeCADCmd >/dev/null; then \
		FreeCADCmd tests/freecad_smoke.py; \
	elif command -v freecadcmd >/dev/null; then \
		freecadcmd tests/freecad_smoke.py; \
	else \
		echo "FreeCADCmd not found"; exit 1; \
	fi

# Show devcontainer tool versions.
verify:
	bash .devcontainer/verify.sh
