# Yocto scarthgap build host for Magic Mirror OS.
#
# Ubuntu 22.04 and 24.04 are both supported scarthgap hosts; 22.04 is the
# default. Override with --build-arg UBUNTU_VERSION=24.04.
#
# This image only provides the build tools. Build it with
# `scripts/docker.sh image` (passes your host UID/GID so files written to the
# bind-mounted host dirs stay owned by you), then `scripts/docker.sh create`.
#
# Equivalent plain docker command:
#   docker build --build-arg USER_UID=$(id -u) --build-arg USER_GID=$(id -g) \
#       -t magic-mirror-builder:22.04 docker/
ARG UBUNTU_VERSION=22.04
FROM ubuntu:${UBUNTU_VERSION}

ARG USERNAME=builder
ARG USER_UID=1000
ARG USER_GID=1000

ENV DEBIAN_FRONTEND=noninteractive

# Package list from the scarthgap reference manual ("Required Packages for the
# Build Host", Ubuntu/Debian), plus a few interactive conveniences.
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential chrpath cpio debianutils diffstat file gawk gcc git \
        iputils-ping libacl1 lz4 locales python3 python3-git python3-jinja2 \
        python3-pexpect python3-pip python3-subunit socat texinfo unzip wget \
        xz-utils zstd \
        bzip2 ca-certificates curl less sudo tmux vim-tiny \
    && rm -rf /var/lib/apt/lists/*

# BitBake requires a UTF-8 locale
RUN sed -i 's/^# *en_US.UTF-8 UTF-8/en_US.UTF-8 UTF-8/' /etc/locale.gen \
    && locale-gen en_US.UTF-8
ENV LANG=en_US.UTF-8 \
    LC_ALL=en_US.UTF-8

# BitBake refuses to run as root: create a user matching the host UID/GID.
# Ubuntu 24.04 images ship an "ubuntu" user with UID 1000; drop it first.
RUN if id ubuntu >/dev/null 2>&1; then userdel -r ubuntu; fi \
    && if getent group "${USER_GID}" >/dev/null; then \
           groupmod -n "${USERNAME}" "$(getent group "${USER_GID}" | cut -d: -f1)"; \
       else \
           groupadd -g "${USER_GID}" "${USERNAME}"; \
       fi \
    && useradd -m -s /bin/bash -u "${USER_UID}" -g "${USER_GID}" "${USERNAME}" \
    && echo "${USERNAME} ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/${USERNAME} \
    && chmod 0440 /etc/sudoers.d/${USERNAME}

USER ${USERNAME}
WORKDIR /home/${USERNAME}

# Mount points for the host repo and work dir, pre-created so they (and their
# parents) are owned by the build user rather than root.
RUN mkdir -p /home/${USERNAME}/magic-mirror /home/${USERNAME}/work

ENV MIRROR_WORKDIR=/home/${USERNAME}/work

RUN git config --global user.name "Magic Mirror Builder" \
    && git config --global user.email "builder@localhost" \
    && git config --global --add safe.directory '*'

CMD ["/bin/bash"]
