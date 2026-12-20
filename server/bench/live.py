"""The acceptance of the plugin and the service on a live Civil 3D, step by step: expected, observed, pass or fail, in
live.md at %TEMP%\\Cemengal\\Civil3DMCP\\Bench.

    python -m bench.live [--windows 2]

It needs a new empty drawing, never saved, and starts the service and the simulated person itself (lab.py): run it, then
load the plugin. Every line it draws is undone or goes with the drawing, which it saves only in its own folder.
"""

import _winapi
import argparse
import asyncio
import contextlib
import json
import socket
import sys
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

from cem_civil3d_mcp.connection import LocalConnection, LocalPort
from cem_civil3d_mcp.profile import CIVIL3D
from cem_civil3d_mcp.tools import ALL_TOOLS

from .lab import FOLDER, Client, Lab, keep, sign_in, sign_out
from .templates import COUNT

LINE = ("var ms=(BlockTableRecord)Transaction.GetObject(SymbolUtilityServices.GetBlockModelSpaceId(Database),OpenMode.ForWrite); "
        "var l=new Line(new Point3d(0,-900,0),new Point3d(5,-900,0)); ms.AppendEntity(l); Transaction.AddNewlyCreatedDBObject(l,true); ")
RULE = "is in ACC (Autodesk Desktop Connector)"  # SavePath.cs
SHORT = 6  # seconds of a call, for the write that times out


class Acceptance:
    def __init__(self, lab: Lab, windows: int):
        self.lab = lab
        self.windows = windows
        self.rows: list[tuple[str, str, str, bool]] = []

    async def step(self, what: str, expected: str, observe: Callable[[], Awaitable[tuple[bool, str]]]) -> None:
        try:
            ok, observed = await observe()
        except Exception as error:  # a step that breaks is a row that fails
            ok, observed = False, f"{type(error).__name__}: {error}"
        print(f"{'PASS' if ok else 'FAIL'}  {what}: {observed[:200]}", flush=True)
        self.rows.append((what, expected, observed, ok))

    def report(self, name: str) -> bool:
        table = "".join("| " + " | ".join(cell.replace("|", "\\|").replace("\n", "<br>")[:500] for cell in (*row[:3], "pasa" if row[3] else "FALLA")) + " |\n" for row in self.rows)
        good = all(row[3] for row in self.rows)
        print(f"report: {keep(name, f'| Paso | Esperado | Observado | |{chr(10)}|---|---|---|---|{chr(10)}{table}')}")
        return good

    # The steps

    async def roles(self) -> None:
        for role, count in (("lector", 10), ("editor", 11), ("admin", 13)):
            async def listed(role=role, count=count):
                async with self.lab.client(role, self.session) as client:
                    names = {tool.name for tool in (await client.mcp.list_tools()).tools} - {CIVIL3D.sessions_tool}
                    return len(names) == count and names <= {tool.name for tool in ALL_TOOLS}, f"{len(names)}: {', '.join(sorted(names))}"
            await self.step(f"Herramientas de {role}", f"{count}", listed)

        async def every_read():
            async with self.lab.client("lector", self.session) as client:
                failed = [f"{tool.name}: {text}" for tool in ALL_TOOLS if tool.role == "lector" and tool.command
                          for good, text, _ in [await client.ask(tool.name)] if not good]
                return not failed, "; ".join(failed) or "las 9 responden"
        await self.step("Un Lector llama a cada herramienta de lectura", "todas responden", every_read)

        for role, tool, arguments, needs in (("lector", "civil3d_screenshot", {"zoomExtents": True}, "editor"), ("lector", "civil3d_save", {}, "editor"),
                                             ("editor", "civil3d_query", {"code": "return 1;"}, "admin"), ("editor", "civil3d_execute", {"code": "return 1;"}, "admin")):
            async def refused(role=role, tool=tool, arguments=arguments, needs=needs):
                async with self.lab.client(role, self.session) as client:
                    good, text, _ = await client.ask(tool, **arguments)
                    return not good and f"needs the CEM role {needs}" in text, text
            await self.step(f"{role} pide {tool} {json.dumps(arguments)}", f"rechazada: hace falta {needs}", refused)

        async def moves():
            async with self.lab.client("editor", self.session) as client:
                good, text, blocks = await client.ask("civil3d_screenshot", zoomExtents=True)
                return good and blocks[0].type == "image", text
        await self.step("Un Editor pide una captura con zoomExtents", "la imagen", moves)

    async def local_socket(self) -> None:
        connection = LocalConnection()

        async def reads():
            info = await connection.call("getDrawingInfo")
            return "objectCounts" in info, json.dumps(info)
        await self.step("Modo por defecto: getDrawingInfo con la clave del fichero", "los datos del dibujo", reads)

        for command, params in (("executeCode", {"code": "return 1;", "readOnly": True}), ("saveDrawing", {}), ("captureView", {"zoomExtents": True}), ("ping", {})):
            async def refused(command=command, params=params):
                try:
                    return False, f"se ejecutó: {await connection.call(command, params)}"
                except Exception as error:
                    return "read-only" in str(error), str(error)
            await self.step(f"Puerto local: {command} {json.dumps(params)}", "rechazado: solo lectura", refused)

        async def no_token():
            def ask() -> str:
                with socket.create_connection(("127.0.0.1", LocalPort.DEFAULT), 5) as plain:
                    plain.sendall(b'{"jsonrpc":"2.0","method":"getDrawingInfo","params":{"auth":"wrong"},"id":"1"}')
                    return plain.makefile(encoding="utf-8").read()
            answer = await asyncio.to_thread(ask)
            return "-33200" in answer and "result" not in answer, answer
        await self.step("Puerto local: una clave equivocada", "rechazada con -33200", no_token)

    async def saving(self, client: Client) -> None:
        acc = FOLDER / "ACCDocs" / "Project"
        link = FOLDER / "link"
        acc.mkdir(parents=True, exist_ok=True)
        with contextlib.suppress(FileExistsError):
            _winapi.CreateJunction(str(acc), str(link))
        for path in (acc / "copy.dwg", link / "copy.dwg"):
            async def refused(path=path):
                good, text, _ = await client.ask("civil3d_save", path=str(path))
                return not good and RULE in text and not path.exists(), text
            await self.step(f"Guardar como {path}", "rechazado: es de ACC, y no hay fichero", refused)
        for empty in (link, acc, acc.parent):
            empty.rmdir()

        async def saved():
            path = FOLDER / f"live-{int(time.time())}.dwg"
            result = await client.get("civil3d_save", path=str(path))
            _, sessions, _ = await client.ask(CIVIL3D.sessions_tool)
            return path.is_file() and path.name in sessions, f"{json.dumps(result)}; etiqueta en civil3d_sessions: {path.name in sessions}"
        await self.step("Guardar como en una carpeta temporal", "el fichero, y la etiqueta de la sesión con su nombre", saved)

        async def another_drawing():
            async def active() -> str:
                return Path((await client.get("civil3d_health"))["drawingName"]).name

            async def labelled() -> bool:
                return await active() in (await client.ask(CIVIL3D.sessions_tool))[1]
            first, documents = await active(), "(vla-get-documents (vlax-get-acad-object))"
            seen = []
            for lisp, is_first in ((f"(vla-add {documents})", False), (f'(vla-activate (vla-item {documents} "{first}"))', True)):
                await client.send(f"(progn (vl-load-com) {lisp} (princ)) ")

                async def there() -> bool:
                    return (await active() == first) == is_first and await labelled()
                seen.append((await client.until(True, there, 60), await active()))
            return all(ok for ok, _ in seen), f"etiqueta = dibujo activo en {seen[0][1]} ({seen[0][0]}) y, de vuelta, en {seen[1][1]} ({seen[1][0]})"
        await self.step("Abrir un dibujo nuevo y volver", "la etiqueta es siempre la del dibujo activo", another_drawing)

        async def in_place():
            return True, json.dumps(await client.get("civil3d_save"))
        await self.step("Guardar en su sitio", "guardado", in_place)

    async def undo(self, client: Client) -> None:
        async def two_steps():
            before = await client.get("civil3d_query", code=COUNT)
            await client.get("civil3d_execute", code=LINE + "return 1;")
            await client.get("civil3d_execute", code=LINE + "return 1;")
            counts = [await client.get("civil3d_query", code=COUNT)]
            for expected in (before + 1, before):
                await client.send("_.U ")
                counts.append(await client.until(expected, lambda: client.get("civil3d_query", code=COUNT)))
            return counts == [before + 2, before + 1, before], f"antes {before}; tras dos escrituras y cada U: {counts}"
        await self.step("Dos civil3d_execute y dos U", "cada U quita una escritura", two_steps)

        async def failed_write():
            before = await client.get("civil3d_query", code=COUNT)
            good, text, _ = await client.ask("civil3d_execute", code=LINE + 'throw new System.Exception("boom");')
            after = await client.get("civil3d_query", code=COUNT)
            return not good and "boom" in text and before == after, f"{text}; entidades: antes {before}, después {after}"
        await self.step("Un civil3d_execute que falla", "el error, y nada en el dibujo", failed_write)

    async def two_windows(self) -> None:
        async with self.lab.client("admin") as client:
            ids = await client.windows(self.windows)

            async def unbound():
                good, text, _ = await client.ask("civil3d_drawing_info")
                return not good and "civil3d_use_session" in text, text
            await self.step("Dos Civil 3D y ninguno elegido", "rechazada: hay que elegir", unbound)
        seen = []
        for session in ids:
            async def bound(session=session):
                async with self.lab.client("admin", session) as chosen:
                    seen.append((await chosen.get("civil3d_health"))["drawingName"])
                    process = await chosen.get("civil3d_query", code="return Environment.ProcessId;")
                    return True, f"proceso {process}, dibujo {seen[-1]}"
            await self.step(f"La sesión {session[:8]}…", "responde su propio Civil 3D", bound)

    async def late_write(self) -> None:
        async with self.lab.client("admin", self.session) as client:
            before = await client.get("civil3d_query", code=COUNT)

            async def gives_up():
                good, text, _ = await client.ask("civil3d_execute", code=LINE + f"System.Threading.Thread.Sleep({SHORT * 3000}); return 1;")
                return not good and "timed out" in text, text
            await self.step(f"Una escritura de {SHORT * 3} s con un límite de {SHORT} s", "se agota el tiempo", gives_up)

            async def held():
                good, text, _ = await client.ask("civil3d_drawing_info")
                return not good and "still running" in text and "not sent" in text, text
            await self.step("Otra llamada mientras sigue", "rechazada en el acto, sin enviarse", held)

            async def freed():
                until = time.monotonic() + SHORT * 10
                while time.monotonic() < until:
                    good, text, _ = await client.ask("civil3d_query", code=COUNT)
                    if good:
                        return int(text) == before + 1, f"entidades: antes {before}, después {text}"
                    await asyncio.sleep(1)
                return False, text
            await self.step("Cuando Civil 3D termina", "vuelve a responder, y la escritura está una sola vez", freed)

            async def undone():
                await client.send("_.U ")
                after = await client.until(before, lambda: client.get("civil3d_query", code=COUNT))
                return after == before, f"entidades {after}"
            await self.step("Una U", "quita esa escritura entera", undone)


async def run(windows: int) -> bool:
    print("Load the plugin in Civil 3D now, with a new empty drawing.", flush=True)
    with Lab() as lab:
        acceptance = Acceptance(lab, windows)
        async with lab.client("admin") as client:
            acceptance.session = (await client.windows(windows))[0]
            if windows > 1:
                await acceptance.two_windows()
                return acceptance.report("live-windows.md")
            await acceptance.roles()
            await acceptance.local_socket()
            await acceptance.undo(client)
            await acceptance.saving(client)
    with Lab(call_timeout=SHORT) as lab:  # the plugin attaches again by itself
        acceptance.lab = lab
        async with lab.client("admin") as client:
            async def again():
                ids = await client.windows(seconds=120)
                return ids == [acceptance.session], f"la misma sesión: {ids == [acceptance.session]}"
            await acceptance.step("El servicio se reinicia", "el complemento vuelve a unirse solo, con su misma sesión", again)
        await acceptance.late_write()
    return acceptance.report("live.md")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--windows", type=int, default=1, help="2: only the steps of two Civil 3D windows")
    options = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")  # a drawing's name may have what the console does not
    sign_in()
    try:
        passed = asyncio.run(run(options.windows))
    finally:
        sign_out()
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
