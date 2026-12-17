"""Accessibility Tree strategy - Semantic element matching via a11y tree."""

from __future__ import annotations

import json
from typing import Optional, Dict, Any, List
from playwright.async_api import Page, CDPSession

from .base import BaseStrategy
from packages.browser-engine.engine import BrowserAction, BrowserStrategy, StrategyResult


class AccessibilityTreeStrategy(BaseStrategy):
    """Semantic element matching via Chromium Accessibility Tree."""

    @property
    def strategy(self) -> BrowserStrategy:
        return BrowserStrategy.ACCESSIBILITY_TREE

    def can_handle(self, action: BrowserAction) -> bool:
        # Best for: semantic queries, form filling, finding elements by role/label
        return action.action in (
            "click", "type", "extract", "wait", "find_by_role", "find_by_label",
            "find_by_text", "form_fill", "accessibility_audit"
        )

    async def execute(self, page: Page, action: BrowserAction) -> StrategyResult:
        cdp = await page.context.new_cdp_session(page)

        try:
            if action.action == "find_by_role":
                return await self._find_by_role(cdp, action)
            elif action.action == "find_by_label":
                return await self._find_by_label(cdp, action)
            elif action.action == "find_by_text":
                return await self._find_by_text(cdp, action)
            elif action.action == "form_fill":
                return await self._form_fill(cdp, page, action)
            elif action.action == "accessibility_audit":
                return await self._accessibility_audit(cdp)
            else:
                # Fall back to standard actions using a11y tree
                return await self._execute_via_a11y(cdp, page, action)
        except Exception as e:
            return StrategyResult(
                success=False,
                error=str(e),
                strategy=self.strategy,
            )

    async def _get_a11y_tree(self, cdp: CDPSession) -> Dict[str, Any]:
        """Get full accessibility tree."""
        await cdp.send("Accessibility.enable")
        tree = await cdp.send("Accessibility.getFullAXTree")
        return tree

    def _find_nodes_by_role(self, tree: Dict, role: str) -> List[Dict]:
        """Find all nodes with given role."""
        nodes = []
        for node in tree.get("nodes", []):
            if node.get("role", {}).get("value") == role:
                nodes.append(node)
        return nodes

    def _find_nodes_by_name(self, tree: Dict, name: str) -> List[Dict]:
        """Find all nodes with given accessible name."""
        nodes = []
        for node in tree.get("nodes", []):
            node_name = node.get("name", {}).get("value", "")
            if name.lower() in node_name.lower():
                nodes.append(node)
        return nodes

    def _find_nodes_by_text(self, tree: Dict, text: str) -> List[Dict]:
        """Find nodes containing text."""
        nodes = []
        for node in tree.get("nodes", []):
            node_name = node.get("name", {}).get("value", "")
            node_value = node.get("value", {}).get("value", "")
            if text.lower() in node_name.lower() or text.lower() in node_value.lower():
                nodes.append(node)
        return nodes

    def _node_to_selector(self, node: Dict) -> Optional[str]:
        """Convert a11y node to CSS selector."""
        # Build selector from node properties
        attrs = []
        if node.get("id"):
            attrs.append(f"#{node['id']}")
        if node.get("attributes"):
            for attr in node["attributes"]:
                if attr.get("name") in ("data-testid", "data-cy", "data-test"):
                    attrs.append(f"[{attr['name']}='{attr['value']}']")
                elif attr.get("name") == "class":
                    classes = attr.get("value", "").split()
                    if classes:
                        attrs.append("." + ".".join(classes[:2]))
        return " ".join(attrs) if attrs else None

    async def _find_by_role(self, cdp: CDPSession, action: BrowserAction) -> StrategyResult:
        """Find element by ARIA role."""
        role = action.params.get("role")
        name = action.params.get("name")
        index = action.params.get("index", 0)

        if not role:
            return StrategyResult(success=False, error="No role provided", strategy=self.strategy)

        tree = await self._get_a11y_tree(cdp)
        nodes = self._find_nodes_by_role(tree, role)

        if name:
            nodes = [n for n in nodes if name.lower() in n.get("name", {}).get("value", "").lower()]

        if not nodes or index >= len(nodes):
            return StrategyResult(success=False, error=f"No element found with role '{role}' at index {index}", strategy=self.strategy)

        node = nodes[index]
        selector = self._node_to_selector(node)

        return StrategyResult(
            success=True,
            output={"node_id": node.get("nodeId"), "selector": selector, "role": role},
            strategy=self.strategy,
            evidence={"total_matches": len(nodes), "selected_index": index},
        )

    async def _find_by_label(self, cdp: CDPSession, action: BrowserAction) -> StrategyResult:
        """Find element by accessible label/name."""
        label = action.params.get("label")
        if not label:
            return StrategyResult(success=False, error="No label provided", strategy=self.strategy)

        tree = await self._get_a11y_tree(cdp)
        nodes = self._find_nodes_by_name(tree, label)

        if not nodes:
            return StrategyResult(success=False, error=f"No element found with label '{label}'", strategy=self.strategy)

        node = nodes[0]
        selector = self._node_to_selector(node)

        return StrategyResult(
            success=True,
            output={"node_id": node.get("nodeId"), "selector": selector, "label": label},
            strategy=self.strategy,
            evidence={"total_matches": len(nodes)},
        )

    async def _find_by_text(self, cdp: CDPSession, action: BrowserAction) -> StrategyResult:
        """Find element by text content."""
        text = action.params.get("text")
        if not text:
            return StrategyResult(success=False, error="No text provided", strategy=self.strategy)

        tree = await self._get_a11y_tree(cdp)
        nodes = self._find_nodes_by_text(tree, text)

        if not nodes:
            return StrategyResult(success=False, error=f"No element found containing text '{text}'", strategy=self.strategy)

        node = nodes[0]
        selector = self._node_to_selector(node)

        return StrategyResult(
            success=True,
            output={"node_id": node.get("nodeId"), "selector": selector, "text": text},
            strategy=self.strategy,
            evidence={"total_matches": len(nodes)},
        )

    async def _form_fill(self, cdp: CDPSession, page: Page, action: BrowserAction) -> StrategyResult:
        """Fill form using accessibility tree for robust field detection."""
        fields = action.params.get("fields", {})  # {label: value}

        if not fields:
            return StrategyResult(success=False, error="No fields provided", strategy=self.strategy)

        tree = await self._get_a11y_tree(cdp)
        filled = []
        errors = []

        for label, value in fields.items():
            nodes = self._find_nodes_by_name(tree, label)
            # Also try by role for inputs
            if not nodes:
                input_nodes = self._find_nodes_by_role(tree, "textbox")
                nodes = [n for n in input_nodes if label.lower() in n.get("name", {}).get("value", "").lower()]

            if not nodes:
                errors.append(f"Field not found: {label}")
                continue

            node = nodes[0]
            selector = self._node_to_selector(node)

            if selector:
                try:
                    await page.fill(selector, value)
                    filled.append(label)
                except Exception as e:
                    errors.append(f"{label}: {e}")
            else:
                errors.append(f"No selector for: {label}")

        return StrategyResult(
            success=len(errors) == 0,
            output={"filled": filled, "errors": errors},
            strategy=self.strategy,
        )

    async def _accessibility_audit(self, cdp: CDPSession) -> StrategyResult:
        """Run basic accessibility audit."""
        tree = await self._get_a11y_tree(cdp)

        issues = []
        for node in tree.get("nodes", []):
            role = node.get("role", {}).get("value")
            name = node.get("name", {}).get("value", "")

            # Check for missing labels on interactive elements
            if role in ("button", "link", "textbox", "checkbox", "radio", "combobox", "menuitem"):
                if not name:
                    issues.append({
                        "type": "missing_label",
                        "role": role,
                        "node_id": node.get("nodeId"),
                    })

            # Check for missing heading hierarchy
            if role == "heading":
                level = node.get("attributes", [])
                # Could check heading levels

        return StrategyResult(
            success=True,
            output={"issues_found": len(issues), "issues": issues},
            strategy=self.strategy,
        )

    async def _execute_via_a11y(self, cdp: CDPSession, page: Page, action: BrowserAction) -> StrategyResult:
        """Execute standard action using a11y tree for element lookup."""
        # Try to find element via a11y tree first
        if action.selector:
            # Use provided selector
            return await self._execute_standard(page, action)

        # Try to find by role/label/text from params
        role = action.params.get("role")
        label = action.params.get("label")
        text = action.params.get("text")

        if role:
            result = await self._find_by_role(cdp, BrowserAction(
                action="find_by_role", params={"role": role, "name": label}
            ))
        elif label:
            result = await self._find_by_label(cdp, BrowserAction(
                action="find_by_label", params={"label": label}
            ))
        elif text:
            result = await self._find_by_text(cdp, BrowserAction(
                action="find_by_text", params={"text": text}
            ))
        else:
            return StrategyResult(success=False, error="No selector or a11y params provided", strategy=self.strategy)

        if not result.success:
            return result

        # Execute action with found selector
        action.selector = result.output.get("selector")
        return await self._execute_standard(page, action)

    async def _execute_standard(self, page: Page, action: BrowserAction) -> StrategyResult:
        """Execute standard action with found selector."""
        if action.action == "click":
            await page.click(action.selector)
            return StrategyResult(success=True, output={"clicked": True}, strategy=self.strategy)
        elif action.action == "type":
            await page.fill(action.selector, "")
            await page.type(action.selector, action.text)
            return StrategyResult(success=True, output={"typed": True}, strategy=self.strategy)
        elif action.action == "extract":
            value = await page.locator(action.selector).inner_text()
            return StrategyResult(success=True, output=value, strategy=self.strategy)
        elif action.action == "wait":
            await page.wait_for_selector(action.selector, state=action.params.get("state", "visible"))
            return StrategyResult(success=True, output={"waited": True}, strategy=self.strategy)

        return StrategyResult(success=False, error=f"Unsupported action: {action.action}", strategy=self.strategy)