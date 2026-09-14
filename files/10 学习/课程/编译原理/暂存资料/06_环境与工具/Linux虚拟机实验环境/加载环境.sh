#!/usr/bin/env bash

export COMPILER_LAB_HOME="${HOME}/compiler-lab"
export CLASSPATH="/usr/share/java/antlr4-runtime.jar${CLASSPATH:+:${CLASSPATH}}"
export PATH="${COMPILER_LAB_HOME}/bin:${PATH}"
