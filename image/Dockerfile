# Runtime image: the official gufo 0.43.0 runtime (ROCm 10.1, nix store) + the patched gufo binary.
# The official /bin/gufo is a small wrapper that puts gufo's patched ROCr runtime on LD_LIBRARY_PATH
# (CWSR save areas in fixed GTT memory) before exec'ing the real binary. We copy that wrapper and point
# it at our binary, so the patched build gets exactly the same libraries as stock gufo.
ARG BASE=ghcr.io/gufo-org/toolboxes/gufo-runtime:0.43.0
FROM ${BASE}
USER root
COPY gufo /opt/ds41/bin/gufo.real
RUN set -e; \
    w="$(readlink -f /bin/gufo)"; \
    sed -E 's#^exec -a "\$0" "[^"]+"#exec -a "$0" "/opt/ds41/bin/gufo.real"#' "$w" > /opt/ds41/bin/gufo; \
    grep -q '/opt/ds41/bin/gufo.real' /opt/ds41/bin/gufo; \
    chmod 755 /opt/ds41/bin/gufo /opt/ds41/bin/gufo.real
USER gufo
ENTRYPOINT ["/opt/ds41/bin/gufo"]
