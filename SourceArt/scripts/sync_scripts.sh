#!/usr/bin/env bash
# copy the C# sources into the assembled project (for compile checks between full assemblies)
set -e
A=/home/claude/work/assembly/RuinsOfAster/Assets
rsync -a --delete --exclude '*.meta' /home/claude/work/unity/Scripts/ $A/Scripts/ --filter='P *.meta'
rsync -a --exclude '*.meta' /home/claude/work/unity/Editor/ $A/Editor/
