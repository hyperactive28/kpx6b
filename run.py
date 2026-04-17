#!/usr/bin/env python3
"""Launch the KPX6B Web Configurator."""

import uvicorn

def main():
    uvicorn.run("web.main:app", host="0.0.0.0", port=8420)

if __name__ == "__main__":
    main()
