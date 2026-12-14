# The harness (the page, the agents' loop, the checks) with its simulators, built from public sources only:
#   ns-3.49 (stock, tag ns-3.49 of gitlab.com/nsnam/ns-3-dev) + scratch/two-hosts and scratch/net of this repository
#   ns-3.43 (stock, tag ns-3.43) + rdma-sim/ (Jakob Krebs' RDMA model and our changes: the files that differ from stock)
# The AI models stay outside: the model server at 127.0.0.1:18000 and OpenRouter (its key given at run time, never in the image).
# Built and checked on GitHub (.github/workflows/docker.yml); how to run it: docs/DOCKER.md.
FROM ubuntu:24.04
LABEL org.opencontainers.image.source="https://github.com/peace7389/loop" \
      org.opencontainers.image.description="The research loop harness with its ns-3 simulators (two hosts, networks, RDMA)"

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        g++ cmake ninja-build make python3 python3-requests git ca-certificates libseccomp2 \
    && rm -rf /var/lib/apt/lists/*

# the user 1000 (the first user of most Linux machines: a mounted folder of theirs is writable); the base image's own user 1000 goes
RUN (userdel -r ubuntu 2>/dev/null || true) && useradd -m -u 1000 -s /bin/bash loop
USER loop
ENV HOME=/home/loop RDMA_SIM=/home/loop/rdma/ns3-rdma
WORKDIR /home/loop

# The processor: ns-3's optimized profile compiles with -march=native (on the lab machine an AMD EPYC 7742, znver2). An image runs on
# other machines, so -march=native is swapped for x86-64-v3 (AVX2 and FMA, as znver2 has) tuned for znver2. docker/smoke.py checks
# that the results stay those stored.
ARG MARCH="-march=x86-64-v3 -mtune=znver2"
ARG NS349_CONF="-d optimized --disable-examples --disable-tests --enable-modules core,network,internet,applications,point-to-point,traffic-control,flow-monitor"
ARG NS343_CONF="-d optimized --disable-examples --disable-tests --enable-modules point-to-point,applications,internet,flow-monitor"

# ns-3.49: the library first (kept in the build cache while only the programs change)
RUN git clone -q --depth 1 --branch ns-3.49 https://gitlab.com/nsnam/ns-3-dev.git project/ns-3.49 \
    && cd project/ns-3.49 \
    && grep -q 'add_compile_options(-march=native -mtune=native)' build-support/macros-and-definitions.cmake \
    && sed -i "s/add_compile_options(-march=native -mtune=native)/add_compile_options(${MARCH})/" build-support/macros-and-definitions.cmake \
    && ./ns3 configure ${NS349_CONF} && ./ns3 build

# ns-3.43 with the RDMA model and our changes
COPY --chown=loop rdma-sim/ /home/loop/rdma-sim/
RUN git clone -q --depth 1 --branch ns-3.43 https://gitlab.com/nsnam/ns-3-dev.git rdma/ns3-rdma \
    && cd rdma-sim && rm README.md FILES.txt sync.sh COMMIT && cp -a . ../rdma/ns3-rdma/ && cd .. && rm -rf rdma-sim \
    && cd rdma/ns3-rdma \
    && grep -q 'add_compile_options(-march=native -mtune=native)' build-support/macros-and-definitions.cmake \
    && sed -i "s/add_compile_options(-march=native -mtune=native)/add_compile_options(${MARCH})/" build-support/macros-and-definitions.cmake \
    && ./ns3 configure ${NS343_CONF} && ./ns3 build \
    && test -x build/scratch/longcable/ns3.43-longcable-optimized

# the two programs of ns-3.49 (a scratch folder is found when ns-3 is configured: configure again, then only they compile)
COPY --chown=loop scratch/two-hosts/ project/ns-3.49/scratch/two-hosts/
COPY --chown=loop scratch/net/ project/ns-3.49/scratch/net/
RUN cd project/ns-3.49 && ./ns3 configure ${NS349_CONF} && ./ns3 build \
    && test -x build/scratch/two-hosts/ns3.49-two-hosts-optimized && test -x build/scratch/net/ns3.49-net-optimized

# the harness, the page and the briefs (sessions/ is left out: mount it, docs/DOCKER.md)
COPY --chown=loop . project/
RUN mkdir -p project/sessions
WORKDIR /home/loop/project
EXPOSE 8600
CMD ["python3", "harness/control.py"]
