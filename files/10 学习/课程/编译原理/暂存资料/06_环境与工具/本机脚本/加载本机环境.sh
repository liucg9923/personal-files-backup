#!/usr/bin/env zsh

TOOL_DIR="${${(%):-%N}:A:h}"
export JAVA_HOME="/opt/homebrew/opt/openjdk"
export PATH="$TOOL_DIR:/opt/homebrew/opt/openjdk/bin:/opt/homebrew/opt/llvm/bin:/opt/homebrew/opt/bison/bin:/opt/homebrew/opt/flex/bin:/opt/homebrew/bin:/opt/homebrew/sbin:$PATH"
export LDFLAGS="-L/opt/homebrew/opt/bison/lib -L/opt/homebrew/opt/flex/lib ${LDFLAGS:-}"
export CPPFLAGS="-I/opt/homebrew/opt/flex/include ${CPPFLAGS:-}"

echo "Compiler study environment loaded."
echo "JAVA_HOME=$JAVA_HOME"
