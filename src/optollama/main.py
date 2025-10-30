import uvicorn


def run() -> None:
    uvicorn.run(
        "optollama.server:app",
        host="0.0.0.0",
        port=8001,
        reload=False,
        factory=False,
    )


if __name__ == "__main__":
    run()
