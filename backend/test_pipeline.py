import asyncio

from app.tta.decomposer import decompose
from app.router.dispatcher import dispatch


async def main():
    subtasks = await decompose(
        "test-case",
        "Find messages from the suspect",
    )

    print("\nSUBTASKS:")
    for subtask in subtasks:
        print(subtask.model_dump())

    findings = await dispatch(subtasks)

    print("\nFINDINGS:")
    for finding in findings:
        print(finding.model_dump())


if __name__ == "__main__":
    asyncio.run(main())