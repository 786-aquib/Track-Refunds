FROM postgres:16-alpine AS builder
RUN apk add --no-cache build-base
ADD --checksum=sha256:a9094dfb85ccdde3cbb295f1086d4c71a20db1d26bf1d6c39f07a7d164033eb4 https://codeload.github.com/pgvector/pgvector/tar.gz/refs/tags/v0.8.1 /tmp/vector.tar.gz
RUN tar xzf /tmp/vector.tar.gz -C /tmp && cd /tmp/pgvector-0.8.1 && make OPTFLAGS="" with_llvm=no && make install DESTDIR=/install with_llvm=no
FROM postgres:16-alpine
COPY --from=builder /install/ /
