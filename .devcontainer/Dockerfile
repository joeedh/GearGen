# Headless Blender + FreeCAD devcontainer for GearGen.
#
# Ubuntu 24.04 has Blender 4.x and FreeCAD 0.21 in the default repositories,
# both of which ship a CLI entry point suitable for headless use:
#   blender --background --python <script.py>
#   FreeCADCmd <script.py>   (bin is sometimes named freecadcmd)
#
# No X / virtual framebuffer is needed for the tests — bmesh and
# Part/Mesh work purely on data.

FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        blender \
        freecad \
        freecad-python3 \
        python3 \
        python3-pip \
        python3-venv \
        python3-pytest \
        git \
        curl \
        ca-certificates \
        nodejs \
        libgl1 \
        libxrender1 \
        libxext6 \
        libxkbcommon0 \
        libsm6 \
        libxi6 \
        xvfb \
        sudo \
    && rm -rf /var/lib/apt/lists/*

# Non-root user (VS Code devcontainers expect `vscode` by default).
ARG USERNAME=vscode
ARG USER_UID=1000
ARG USER_GID=1000
RUN groupadd --gid $USER_GID $USERNAME 2>/dev/null || true \
    && (id -u $USERNAME >/dev/null 2>&1 || useradd --uid $USER_UID --gid $USER_GID -m $USERNAME) \
    && echo "$USERNAME ALL=(root) NOPASSWD:ALL" > /etc/sudoers.d/$USERNAME \
    && chmod 0440 /etc/sudoers.d/$USERNAME

# Blender 4.x ships its own bundled Python; the CLI works out of the box:
#   blender --version
# FreeCAD installs FreeCADCmd which drops into its bundled Python with the
# FreeCAD / Part / Mesh modules preloaded.

# Some FreeCAD installs ship the binary as `freecadcmd` (lowercase) — alias it.
RUN if [ ! -x /usr/bin/FreeCADCmd ] && [ -x /usr/bin/freecadcmd ]; then \
        ln -s /usr/bin/freecadcmd /usr/local/bin/FreeCADCmd; \
    fi

WORKDIR /workspaces/GearGen
USER $USERNAME
