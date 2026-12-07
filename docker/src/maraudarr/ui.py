#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# ui.py: Present Maraudarr's interactive and plain terminal experiences.
#

"""Professional, lightly pirate-themed terminal presentation for Maraudarr."""

from __future__ import annotations

import os
import shlex
import sys
from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from prompt_toolkit.styles import Style

from maraudarr.models import Preset, Service, StackPlan

# The plain CLI remains usable when terminal presentation dependencies are absent.
try:
    import questionary as prompts
    import rich.console as rich_console
except ImportError:  # pragma: no cover - dependency-free developer execution
    prompts = None
    rich_console = None

RICH_AVAILABLE = prompts is not None and rich_console is not None


def _prompt_style() -> Style:
    """Build terminal colors only when the interactive dependency is available."""
    if prompts is None:
        raise UserCancelled("Interactive configuration requires Questionary.")

    return prompts.Style(
        [
            ("qmark", "fg:#f2c14e bold"),
            ("question", "bold"),
            ("answer", "fg:#52b788 bold"),
            ("pointer", "fg:#f2c14e bold"),
            ("highlighted", "fg:#f2c14e bold"),
            ("selected", "fg:#52b788"),
            ("separator", "fg:#6c757d"),
            ("instruction", "fg:#8d99ae"),
            ("text", ""),
            ("disabled", "fg:#6c757d italic"),
        ]
    )


PRESET_ICONS = {
    "plundarr": "🏴‍☠️",
    "boudoirr": "🔞",
    "jellyfin": "🎞️",
    "plex": "📺",
    "calibre-web-automated": "📚",
    "duplex": "🎭",
    "watchtower": "🔭",
    "portainer": "🚢",
    "custom": "🧩",
}

CATEGORY_ICONS = {
    "VPN foundation": "🛡️",
    "Indexing": "🗺️",
    "Download clients": "⬇️",
    "Media automation": "⚙️",
    "Media experience": "🍿",
    "Media servers": "📺",
    "Plex utilities": "🎭",
    "Operations": "🧹",
    "Monitoring and notifications": "📡",
}


class UserCancelled(RuntimeError):
    """Represent an intentional cancellation rather than a generator failure."""


class UI:
    """Render Maraudarr output consistently in rich and plain terminals.

    Rich presentation is used only when optional dependencies are available,
    styled output is allowed, and the caller did not request plain mode.

    Attributes:
        plain: Whether output uses dependency-free text presentation.
        console: Rich console instance, or ``None`` in plain mode.
    """

    def __init__(self, plain: bool = False) -> None:
        """Create a terminal presenter.

        Args:
            plain: Force dependency-free output even when Rich is available.
                The ``NO_COLOR`` environment variable also enables this mode.
        """
        self.plain = plain or not RICH_AVAILABLE or bool(os.environ.get("NO_COLOR"))
        self.console = None if self.plain or rich_console is None else rich_console.Console()

    def welcome(self) -> None:
        """Display Maraudarr's purpose before listing available choices."""
        message = (
            "[bold]Choose a preset and services to generate your "
            "Plundarr Docker Compose stack.[/bold]"
        )
        if self.console:
            from rich.panel import Panel

            self.console.print(
                Panel(
                    message,
                    title="🏴‍☠️  Maraudarr",
                    border_style="#f2c14e",
                    padding=(1, 3),
                )
            )
        else:
            print("Maraudarr")
            print("Generate one reusable Plundarr Docker Compose stack.\n")

    def show_presets(
        self,
        presets: list[Preset],
        service_lookup: dict[str, Service],
    ) -> None:
        """List presets with their exact default services.

        Args:
            presets: Presets to display in caller-supplied order.
            service_lookup: Service metadata keyed by catalog identifier.
        """
        if self.console:
            from rich import box
            from rich.table import Table

            table = Table(
                title="🗺️  Available Voyages",
                box=box.ROUNDED,
                header_style="bold",
            )
            table.add_column("Voyage", style="#f2c14e", no_wrap=True)
            table.add_column("Built for")
            table.add_column("Included by default")
            for preset in presets:
                ordered_services = sorted(
                    (service_lookup[item] for item in preset.services),
                    key=lambda service: service.order,
                )
                cargo = ", ".join(service.title for service in ordered_services)
                table.add_row(
                    preset.title,
                    preset.description,
                    cargo or "Choose your own",
                )
            self.console.print(table)
            return

        print("🗺️ Preset voyages")
        for preset in presets:
            ordered_services = sorted(
                (service_lookup[item] for item in preset.services),
                key=lambda service: service.order,
            )
            cargo = ", ".join(service.title for service in ordered_services)
            print(
                f"\n{PRESET_ICONS.get(preset.id, '⚓')} {preset.title}\n"
                f"  {preset.description}\n"
                f"  Included by default: {cargo or 'Choose your own'}"
            )

    def choose_preset(self, presets: list[Preset]) -> str:
        """Prompt for one preset in an interactive terminal.

        Args:
            presets: Ordered choices presented to the user.

        Returns:
            Stable identifier of the selected preset.

        Raises:
            UserCancelled: If no interactive terminal is available or the user
                exits without choosing a preset.
        """
        if self.plain or prompts is None or not sys.stdin.isatty():
            raise UserCancelled("Interactive configuration requires a terminal.")
        answer = prompts.select(
            "🗺️  Choose a preset",
            choices=[prompts.Choice(preset.title, preset.id) for preset in presets],
            style=_prompt_style(),
            use_shortcuts=True,
        ).ask()
        if answer is None:
            raise UserCancelled("Voyage cancelled before leaving port.")
        return str(answer)

    def show_service_choices(self, services: list[Service]) -> None:
        """Explain selectable services before interactive checkbox prompts.

        Args:
            services: Selectable services in desired presentation order.
        """
        if self.console:
            from rich import box
            from rich.table import Table

            table = Table(
                title="🧩 Available Cargo",
                box=box.ROUNDED,
                header_style="bold",
            )
            table.add_column("Category", style="#f2c14e", no_wrap=True)
            table.add_column("Service", style="bold", no_wrap=True)
            table.add_column("What it adds")
            previous_category = ""
            for index, service in enumerate(services):
                category = service.category if service.category != previous_category else ""
                next_category = services[index + 1].category if index + 1 < len(services) else None
                table.add_row(
                    category,
                    service.title,
                    service.description,
                    end_section=service.category != next_category,
                )
                previous_category = service.category
            self.console.print(table)
            return

        print("🧰 Service cargo")
        category = ""
        for service in services:
            if service.category != category:
                category = service.category
                print(f"\n{CATEGORY_ICONS.get(category, '🧩')} {category}")
            print(f"  {service.title:<18} {service.description}")

    def choose_services(
        self,
        services: list[Service],
        selected: set[str],
    ) -> set[str]:
        """Collect service choices grouped by category.

        Args:
            services: Selectable services in category and presentation order.
            selected: Service IDs checked when each category prompt opens.

        Returns:
            Service IDs checked across every category.

        Raises:
            UserCancelled: If no interactive terminal is available or the user
                exits any category prompt.
        """
        if self.plain or prompts is None or not sys.stdin.isatty():
            raise UserCancelled("Interactive configuration requires a terminal.")

        grouped_services: dict[str, list[Service]] = defaultdict(list)
        for service in services:
            grouped_services[service.category].append(service)

        chosen: set[str] = set()
        for category, category_services in grouped_services.items():
            answers = prompts.checkbox(
                f"🧩 {category}",
                choices=[
                    prompts.Choice(
                        service.title,
                        service.id,
                        checked=service.id in selected,
                    )
                    for service in category_services
                ],
                style=_prompt_style(),
                instruction="Space selects cargo; Enter continues",
            ).ask()
            if answers is None:
                raise UserCancelled("Voyage cancelled while loading cargo.")
            chosen.update(str(answer) for answer in answers)
        return chosen

    def show_plan(self, plan: StackPlan) -> None:
        """Present the resolved service manifest before writing files.

        Args:
            plan: Fully resolved stack plan, including automatic dependencies.
        """
        recommendations = sorted(
            {
                companion
                for service in plan.services
                for companion in service.recommended
                if companion not in plan.service_ids
            }
        )

        if self.console:
            from rich.panel import Panel
            from rich.table import Table

            summary = Table.grid(padding=(0, 2))
            summary.add_column(style="bold")
            summary.add_column()
            summary.add_row("Preset", plan.preset.title)
            summary.add_row("Services", str(len(plan.services)))
            summary.add_row(
                "Cargo",
                ", ".join(service.title for service in plan.services),
            )
            self.console.print(Panel(summary, title="⚓ Stack Manifest", border_style="#2a9d8f"))
            if recommendations:
                self.console.print(
                    "Recommended integrations (optional): " + ", ".join(recommendations)
                )

            if plan.auto_added:
                self.console.print(
                    "[bold #f2c14e]Dependency check:[/] "
                    + ", ".join(plan.auto_added)
                    + " joined the fleet automatically."
                )
            return

        print(f"Preset: {plan.preset.title}")
        print("Services: " + ", ".join(service.id for service in plan.services))

        if recommendations:
            print("Recommended integrations (optional): " + ", ".join(recommendations))

    def confirm(self) -> bool:
        """Confirm a plan when attached to an interactive terminal.

        Returns:
            ``True`` for a confirmed prompt or any non-interactive plain run.

        Raises:
            UserCancelled: If the user dismisses the confirmation prompt.
        """
        if self.plain or prompts is None or not sys.stdin.isatty():
            return True
        answer = prompts.confirm(
            "⚒️  Generate these stack files?",
            default=True,
            style=_prompt_style(),
        ).ask()
        if answer is None:
            raise UserCancelled("Voyage cancelled before the stack was built.")
        return bool(answer)

    def progress(self, message: str) -> None:
        """Print one generation progress message.

        Args:
            message: User-facing status text to display unchanged.
        """
        if self.console:
            self.console.print(message)
        else:
            print(message)

    def success(
        self,
        plan: StackPlan,
        compose_path: str,
        env_path: str,
        config_path: str,
    ) -> None:
        """Report generated artifacts and context-aware launch instructions.

        Args:
            plan: Generated plan used to select relevant follow-up steps.
            compose_path: Display path to the generated Compose chart.
            env_path: Display path to the generated environment file.
            config_path: Display path to the generated config root.
        """
        # Translate the standard container output mount into host-relative paths.
        display_paths: list[str] = []
        for path in (compose_path, env_path, config_path):
            try:
                display_paths.append(str(Path(path).relative_to("/output")))
            except ValueError:
                display_paths.append(path)

        compose_display, env_display, config_display = display_paths
        output_directory = shlex.quote(str(Path(compose_display).parent))
        commands = (
            f"cd {output_directory}",
            "docker compose config --quiet",
            "docker compose up --detach --pull always",
            "docker compose ps",
        )
        selected = set(plan.service_ids)
        steps: list[str] = [
            f"Edit {env_display}; review host paths, user/group IDs, timezone, and ports."
        ]
        if "privateerr" in selected:
            steps.append("Set PIA_USER and PIA_PASS in .env.")
        if selected.intersection(
            {
                "imagemaid",
                "kometa",
                "notifiarr",
                "overlay-reset",
                "pattrmm",
                "tautulli",
            }
        ):
            steps.append("Check Kometa, Plex, and config paths in .env.")
        if "themerr" in selected:
            steps.append(
                "Keep the Themerr encryption key with state backups and check host-user permissions."
            )
            steps.append(
                "Open Themerr's HTTPS UI, finish admin setup, and connect Plex and Jellyfin."
            )
        if "calibre-web-automated" in selected:
            steps.append("Check CWA config, ingest, and library paths in .env.")
        if "velvarr" in selected:
            steps.append("Keep VELVARR_SECRET_KEY with backups; read VELVARR_SETUP_SECRET locally.")
            steps.append("Open Velvarr, finish owner setup with Jellyfin, then connect Whisparr.")
        if "cruisarr" in selected:
            steps.append(
                "Authenticate the deployment host to ghcr.io before pulling private Cruisarr images."
            )
            steps.append("Check Cruisarr's config permissions and browser origin in .env.")
            steps.append(
                "Keep CRUISARR_SECRET_KEY with backups; read CRUISARR_SETUP_SECRET locally."
            )
            steps.append(
                "Choose Stash only with a local owner or sign in with Jellyfin, "
                "then connect Whisparr."
            )

        if "stash" in selected:
            steps.append("Review Stash's media paths and permissions in .env before launch.")
            steps.append(
                "After launch, create a Stash account and scan only the intended video libraries."
            )

        if selected.intersection({"whisparr", "whisparr-alt"}):
            steps.append("Check Whisparr import, movie, scene, and recycle paths in .env.")
            steps.append(
                "Use /data as the root, import as the import format, and /data/recycle as the recycling bin."
            )

        if "whisparr-alt" in selected:
            steps.append("Keep Whisparr Alt's config, host libraries, and recycling bin separate.")
            steps.append(
                "Choose its metadata source; give Prowlarr its API key and use a distinct download category."
            )

        if "recyclarr" in selected:
            steps.append("Set Recyclarr API keys and preview the sync before applying it.")
        if selected.intersection(
            {
                "bazarr",
                "duplicati",
                "jellyfin",
                "stash",
                "lidarr",
                "nzbget",
                "plex",
                "qbittorrent",
                "radarr",
                "sabnzbd",
                "sonarr",
                "sonarr-anime",
                "whisparr",
                "whisparr-alt",
            }
        ):
            steps.append("Check download, media, and config paths in .env.")
        if "homepage" in selected:
            steps.append(
                "Set HOMEPAGE_LAN_HOST to the NAS hostname or IP for direct links. For a proxy, set HOMEPAGE_EXTERNAL_URL and HOMEPAGE_ALLOWED_HOSTS."
            )
            steps.append(
                "After startup, open that address and sign in with HOMEPAGE_AUTH_PASSWORD from .env."
            )

        if self.console:
            from rich.panel import Panel
            from rich.table import Table

            table = Table.grid(padding=(0, 2))
            table.add_column(style="bold")
            table.add_column()
            table.add_row("Compose file", compose_display)
            table.add_row("Settings", env_display)
            table.add_row("Application config", config_display)
            table.add_row("Services", str(len(plan.services)))
            self.console.print(
                Panel(
                    table,
                    title=f"✅ {plan.preset.title} files generated",
                    border_style="#52b788",
                )
            )
            self.console.print("\n[bold]Review your settings:[/]")
            for number, step in enumerate(steps, start=1):
                self.console.print(f"  {number}. {step}", markup=False)
            self.console.print("\n[bold]Then run on the host:[/]")
            for command in commands:
                self.console.print(f"  {command}", markup=False)
            self.console.print(
                f"\nFrom a repository checkout, you can also use make up PRESET={plan.preset.id}."
            )
            return

        print(
            f"{plan.preset.title} files generated: {compose_display}, {env_display}, and {config_display}"
        )
        for number, step in enumerate(steps, start=1):
            print(f"{number}. {step}")
        print("\nThen run on the host:")
        for command in commands:
            print(f"  {command}")
        print(f"\nFrom a repository checkout, you can also use make up PRESET={plan.preset.id}.")

    def show_generate_command(self, plan: StackPlan) -> None:
        """Print a Make command that reconstructs the interactive selection."""
        defaults = set(plan.preset.services)
        selected = set(plan.service_ids).difference(plan.auto_added)
        added = ",".join(sorted(selected - defaults))
        removed = ",".join(sorted(defaults - selected))
        command = shlex.join(
            [
                "make",
                "generate",
                f"PRESET={plan.preset.id}",
                f"ADD_SERVICES={added}",
                f"REMOVE_SERVICES={removed}",
            ]
        )
        heading = "Generate this service selection again from the repository root:"
        if self.console:
            self.console.print(f"\n{heading}", style="bold")
            self.console.print(command, markup=False, highlight=False, soft_wrap=True)
        else:
            print(f"\n{heading}\n{command}")

    def error(self, message: str, fix: str | None = None) -> None:
        """Display a generator failure and optional corrective action.

        Args:
            message: Concrete failure explanation.
            fix: Optional next action that may correct the failure.
        """
        body = message
        if fix:
            body += f"\n\n[bold]Fix:[/] {fix}"
        if self.console:
            from rich.panel import Panel

            self.console.print(
                Panel(body, title="☠️ Maraudarr could not finish", border_style="red")
            )
        else:
            print(f"Error: {message}", file=sys.stderr)
            if fix:
                print(f"Fix: {fix}", file=sys.stderr)

    def cancelled(self, message: str) -> None:
        """Display an intentional cancellation without reporting failure.

        Args:
            message: Cancellation reason to present to the user.
        """
        if self.console:
            from rich.panel import Panel

            self.console.print(Panel(message, title="⚓ Voyage Cancelled", border_style="#f2c14e"))
        else:
            print(message)
