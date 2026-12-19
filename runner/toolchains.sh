#!/bin/sh
# The languages of metope-base that Debian has too old or not at all (Dockerfile.base): fixed versions, straight from
# their makers, each file checked against its hash before anything is unpacked. For this server's processor only.
# A newer version: change version and both hashes (the makers publish them next to the files).
set -eu
case "$(dpkg --print-architecture)" in
  arm64) arch=arm64 x=arm64 rust=aarch64 ;;
  amd64) arch=amd64 x=x64 rust=x86_64 ;;
  *) echo "toolchains: unknown processor" >&2; exit 1 ;;
esac
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

pick() { [ "$arch" = arm64 ] && echo "$1" || echo "$2"; }
get() {   # URL, sha256 or sha512: the file is $tmp/file
  curl -fsSL --retry 3 -o "$tmp/file" "$1"
  if [ "${#2}" = 128 ]; then sum=sha512sum; else sum=sha256sum; fi
  echo "$2  $tmp/file" | $sum -c --quiet -
}

NODE=24.24.0
get "https://nodejs.org/dist/v$NODE/node-v$NODE-linux-$x.tar.xz" "$(pick \
  1d72b6c0f94bed300f455af7a57c373b1b899cf6768c51176b336a200db5de31 \
  e18f625c59096773a08eabc889e41a9b44a265478ca3ad36441b66f8216dde17)"
tar -xJf "$tmp/file" -C /usr/local --strip-components=1 --no-same-owner --exclude='*.md' --exclude=LICENSE

RUST=1.100.1 DAY=2026-11-27
rust_part() {   # name, hash arm64, hash amd64
  get "https://static.rust-lang.org/dist/$DAY/$1-$RUST-$rust-unknown-linux-gnu.tar.xz" "$(pick "$2" "$3")"
  mkdir "$tmp/rust" && tar -xJf "$tmp/file" -C "$tmp/rust" --strip-components=1 --no-same-owner
  "$tmp/rust/install.sh" --prefix=/usr/local --disable-ldconfig >/dev/null
  rm -rf "$tmp/rust"
}
rust_part rustc 1c195c642704e29d908f784e4df6b3fd90bc792f8ac8a1b222b1dfa36c8f9e40 \
  e8e8f0a79da23a7526aea34f2da59e96ea8f51e4ef5e5a3831f71f41e63a495e
rust_part rust-std 0d3133492cb063e54073458f05dc59d7ec05a944f6942f47854b6aef74b6ec26 \
  27c6ff8ce7d6a968dc98c74e0c214a92a1e7b61d7c2b027189040bc649a4bdc1
rust_part cargo c1996df187de68a3b637a211424ad17988c78eed483199067333081f38989ee9 \
  f0a81f7ea2e3238e85fadb3b9f5bc03111ed368697a04dd350567f6ed836d638
rust_part clippy 36a39a923464d01444ec50b61704abbeefff2f226ad1b0b12e3081f6852aad9c \
  b52b5e99cefde12a46f861c39f335a4fc441e5c56bddf1f4884536ebf29a6fd7
rust_part rustfmt c6a64e6b7fd254fb1aa30c64dc41df583f55a3366f42831b1a2d3103701eeea4 \
  26c96dbf9253c9be9c340233d91ca9e385095335fd8a97a2698373e188620461
rm -rf /usr/local/share/doc /usr/local/share/man

GO=1.27.5
get "https://go.dev/dl/go$GO.linux-$arch.tar.gz" "$(pick \
  6646f0fca41f88090aef3ebbfc2b93a80b33c329f16f8a140302809eea0ebbdb \
  174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91)"
tar -xzf "$tmp/file" -C /opt --no-same-owner --exclude='go/test' --exclude='go/doc' --exclude='go/api'
ln -s /opt/go/bin/go /opt/go/bin/gofmt /usr/local/bin/

DOTNET=10.0.405
get "https://builds.dotnet.microsoft.com/dotnet/Sdk/$DOTNET/dotnet-sdk-$DOTNET-linux-$x.tar.gz" "$(pick \
  edd11c67120c01ca567547f5eaf018fbff6dad7f3bf09b2528b81f4e52c99aec931be3a486552578b988937ef3fabf7a097e9d9fdc91473c79503ae3cee8d7bb \
  04194d97c08e371b9a91fa0617ad23dc6b228d3f7c776201c01af1433d569f95f3f30c88c6617c3bbc70f54eb8b4c4333a8b02bdb3ec80fb684dce54e2a37da5)"
mkdir /opt/dotnet && tar -xzf "$tmp/file" -C /opt/dotnet --no-same-owner
ln -s /opt/dotnet/dotnet /usr/local/bin/dotnet
