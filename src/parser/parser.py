from __future__ import annotations

from dataclasses import replace

from parser.ast import (
    BinaryOperator,
    Expr,
    ExprKind,
    Parameter,
    ParameterType,
    Program,
    Span,
    Stmt,
    StmtKind,
    UnaryOperator,
)
from parser.errors import ParseError, ParseIssue, ParseIssueCode
from parser.lexer import Token, tokenize

TYPES = {item.value for item in ParameterType}

BUILTINS = {
    "gcd",
    "mod",
    "abs",
    "div",
    "num",
    "denom",
    "frac",
    "deg",
    "coeff",
    "set_coeff",
    "set_coef",
}


class Parser:
    def __init__(self, source: str) -> None:
        self.source = source
        self.lines = source.splitlines(keepends=True)

        self.line_offsets = []
        pos = 0
        for line in self.lines:
            self.line_offsets.append(pos)
            pos += len(line)

        self.index = 0
        self.issues: list[ParseIssue] = []
        self.inputs: list[Parameter] = []
        self.outputs: list[Parameter] = []
        self.input_condition: Expr | None = None
        self.output_condition: Expr | None = None
        self.meaningful: list[tuple[int, str]] = [
            (n, line.rstrip("\r\n"))
            for n, line in enumerate(self.lines)
            if line.strip()
        ]

    def parse(self) -> Program:
        if not self.meaningful:
            self.error(
                ParseIssueCode.EMPTY_PROGRAM,
                "Программа не должна быть пустой",
                Span(0, 0, 1, 1),
            )
            self.raise_if_errors()

        input_rows = [
            (idx, n, line)
            for idx, (n, line) in enumerate(self.meaningful)
            if line.lstrip().startswith("input ")
        ]
        output_rows = [
            (idx, n, line)
            for idx, (n, line) in enumerate(self.meaningful)
            if line.lstrip().startswith("output ")
        ]

        if len(input_rows) > 1:
            for _, n, line in input_rows[1:]:
                self.error(
                    ParseIssueCode.DUPLICATE_INPUT,
                    "Заголовок input может быть только один",
                    self.line_span(n, line),
                )

        if len(output_rows) > 1:
            for _, n, line in output_rows[1:]:
                self.error(
                    ParseIssueCode.DUPLICATE_OUTPUT,
                    "Заголовок output может быть только один",
                    self.line_span(n, line),
                )

        first_output_idx = (
            output_rows[0][0] if output_rows else len(self.meaningful)
        )
        parsed_input_lines: set[int] = set()

        for input_idx, n, line in input_rows:
            if input_idx > first_output_idx:
                self.error(
                    ParseIssueCode.HEADER_ORDER,
                    "Заголовок input должен находиться до output",
                    self.line_span(n, line),
                )
            else:
                self.parse_header(n, "input")
                parsed_input_lines.add(n)

        self.meaningful = [
            (n, line)
            for (n, line) in self.meaningful
            if n not in parsed_input_lines
        ]

        body, self.index = self.parse_block(0, 0, stop_words={"output"})

        if self.index < len(self.meaningful) and self.meaningful[self.index][
            1
        ].lstrip().startswith("output "):
            n, _ = self.meaningful[self.index]
            self.parse_header(n, "output")
            self.index += 1

        if self.index < len(self.meaningful):
            n, line = self.meaningful[self.index]
            self.error(
                ParseIssueCode.AFTER_OUTPUT,
                "После output не должно быть инструкций",
                self.line_span(n, line),
            )

        self.raise_if_errors()
        return Program(
            self.inputs,
            self.input_condition,
            body,
            self.outputs,
            self.output_condition,
            Span(0, len(self.source), 1, 1),
        )

    def parse_header(self, n: int, kind: str) -> None:
        line = self.lines[n].rstrip("\r\n")
        prefix = kind + " "
        stripped = line.strip()
        rest = stripped[len(prefix) :]

        if ":" not in rest:
            self.error(
                ParseIssueCode.HEADER_COLON,
                f"После {kind} ожидается ':' и предикат",
                self.line_span(n, line),
            )
            return

        decl, cond = rest.split(":", 1)
        params = []

        for item in decl.split(","):
            parts = item.strip().split()

            if len(parts) != 2 or parts[0] not in TYPES:
                self.error(
                    ParseIssueCode.PARAMETER,
                    f"Ожидается '<тип> <имя>', получено: {item.strip()}",
                    self.line_span(n, line),
                )
                continue

            params.append(
                Parameter(parts[0], parts[1], self.line_span(n, line))
            )

        cond_text = cond.strip()
        cond_pos = line.index(":") + 1
        cond_pos += len(line[cond_pos:]) - len(line[cond_pos:].lstrip())

        condition = self.parse_expr_text(cond_text, n, line, cond_pos)

        if kind == "input":
            self.inputs = params
            self.input_condition = condition
        else:
            self.outputs = params
            self.output_condition = condition

    def parse_block(
        self, start: int, indent: int, stop_words: set[str]
    ) -> tuple[list[Stmt], int]:
        meaningful = self.meaningful

        out = []
        i = start

        while i < len(meaningful):
            n, line = meaningful[i]
            spaces = len(line) - len(line.lstrip(" "))
            stripped = line.strip()

            if (
                spaces < indent
                or stripped.startswith("else:")
                or stripped.startswith("invariant ")
                or stripped.startswith("variant ")
                or any(stripped.startswith(w + " ") for w in stop_words)
            ):
                break

            if spaces != indent:
                self.error(
                    ParseIssueCode.INDENT,
                    f"Ожидается отступ {indent} пробелов (получено {spaces})",
                    self.line_span(n, line),
                )
                i += 1
                continue

            if stripped.startswith("output "):
                break

            stmt, next_i = self.parse_statement(meaningful, i, indent)

            if stmt:
                out.append(stmt)

            i = max(next_i, i + 1)

        return out, i

    def parse_statement(
        self, lines: list[tuple[int, str]], i: int, indent: int
    ) -> tuple[Stmt | None, int]:
        n, line = lines[i]
        s = line.strip()
        span = self.line_span(n, line)
        line_pos = line.index(s)

        if s == "skip":
            return Stmt(StmtKind.SKIP, span), i + 1

        if s.startswith("assert "):
            text_pos = line_pos + len("assert ")
            return Stmt(
                StmtKind.ASSERT,
                span,
                {"condition": self.parse_expr_text(s[7:], n, line, text_pos)},
            ), i + 1

        if s.startswith("assume "):
            text_pos = line_pos + len("assume ")
            return Stmt(
                StmtKind.ASSUME,
                span,
                {"condition": self.parse_expr_text(s[7:], n, line, text_pos)},
            ), i + 1

        if s.startswith("if "):
            cond_text = s[3:].rstrip()

            if not cond_text.endswith(":"):
                self.error(
                    ParseIssueCode.IF_COLON,
                    "После условия if ожидается ':'",
                    span,
                )
            else:
                cond_text = cond_text[:-1].rstrip()

            text_pos = line_pos + 3
            cond = self.parse_expr_text(cond_text, n, line, text_pos)

            then_body, j = self.parse_block(i + 1, indent + 4, set())
            else_body = []

            if j < len(lines) and lines[j][1].strip() == "else:":
                else_body, j = self.parse_block(j + 1, indent + 4, set())

            return Stmt(
                StmtKind.IF,
                span,
                {
                    "condition": cond,
                    "then_body": then_body,
                    "else_body": else_body,
                },
            ), j

        if s.startswith("while "):
            cond_text = s[6:].rstrip()

            if not cond_text.endswith(":"):
                self.error(
                    ParseIssueCode.WHILE_COLON,
                    "После условия while ожидается ':'",
                    span,
                )
            else:
                cond_text = cond_text[:-1].rstrip()

            text_pos = line_pos + 6
            cond = self.parse_expr_text(cond_text, n, line, text_pos)

            body, j = self.parse_block(i + 1, indent + 4, set())

            invariant = None
            variant = None

            if j < len(lines) and lines[j][1].strip().startswith("invariant "):
                inv_n, inv_line = lines[j]
                inv_stripped = inv_line.strip()
                inv_text = inv_stripped[10:]
                inv_pos = inv_line.index(inv_stripped) + 10

                invariant = self.parse_expr_text(
                    inv_text, inv_n, inv_line, inv_pos
                )
                j += 1
            else:
                self.error(
                    ParseIssueCode.MISSING_INVARIANT,
                    "Для while обязателен invariant",
                    span,
                )

            if j < len(lines) and lines[j][1].strip().startswith("variant "):
                var_n, var_line = lines[j]
                var_stripped = var_line.strip()
                var_text = var_stripped[8:]
                var_pos = var_line.index(var_stripped) + 8

                variant = self.parse_expr_text(
                    var_text, var_n, var_line, var_pos
                )
                j += 1

            return Stmt(
                StmtKind.WHILE,
                span,
                {
                    "condition": cond,
                    "body": body,
                    "invariant": invariant,
                    "variant": variant,
                },
            ), j

        parts = s.split(None, 2)

        if len(parts) == 3 and parts[0] in TYPES and "=" in parts[2]:
            name = parts[1]
            equal_pos = line.index("=")
            expr_text = parts[2].split("=", 1)[1].strip()

            text_pos = equal_pos + 1
            text_pos += len(line[text_pos:]) - len(line[text_pos:].lstrip())

            value = self.parse_expr_text(expr_text, n, line, text_pos)

            return Stmt(
                StmtKind.ASSIGN,
                span,
                {
                    "type_name": ParameterType(parts[0]),
                    "name": name,
                    "value": value,
                },
            ), i + 1

        self.error(
            ParseIssueCode.UNKNOWN_STATEMENT,
            f"Неизвестная инструкция: {s}",
            span,
        )

        return None, i + 1

    def line_span(self, n: int, line: str) -> Span:
        start = (
            self.line_offsets[n]
            if n < len(self.line_offsets)
            else len(self.source)
        )

        return Span(start, start + len(line), n + 1, 1)

    def parse_expr_text(
        self, text: str, n: int, line: str, text_pos: int
    ) -> Expr:
        base = self.line_offsets[n] + text_pos
        base_col = text_pos + 1

        try:
            toks = tokenize(text)
            ep = ExpressionParser(toks)
            expr = ep.parse()

            shift_expr(expr, base, n + 1, base_col)

            return expr

        except ParseError as e:
            for issue in e.issues:
                span = issue.span

                shifted_span = Span(
                    base + span.start,
                    base + span.end,
                    n + 1,
                    base_col + span.column - 1,
                )

                self.issues.append(
                    ParseIssue(
                        issue.code,
                        issue.message,
                        shifted_span,
                    )
                )

            return Expr(ExprKind.ERROR, span=self.line_span(n, line))

    def error(
        self, code: ParseIssueCode | str, message: str, span: Span
    ) -> None:
        self.issues.append(ParseIssue(code, message, span))

    def raise_if_errors(self) -> None:
        if self.issues:
            raise ParseError(self.issues)


def shift_expr(expr: Expr, base: int, line: int, col: int) -> None:
    if expr.span:
        expr.span = Span(
            base + expr.span.start,
            base + expr.span.end,
            line,
            col + expr.span.column - 1,
        )

    for a in expr.args:
        shift_expr(a, base, line, col)


class ExpressionParser:
    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.i = 0
        self.issues: list[ParseIssue] = []

    @property
    def current(self) -> Token:
        return self.tokens[self.i]

    def take(self) -> Token:
        t = self.current
        if self.i < len(self.tokens) - 1:
            self.i += 1
        return t

    def accept(self, kind: str) -> Token | None:
        if self.current.kind == kind:
            return self.take()
        return None

    def expect(self, kind: str) -> Token:
        t = self.accept(kind)

        if not t:
            raise ParseError(
                [
                    ParseIssue(
                        ParseIssueCode.EXPECTED_TOKEN,
                        f"Ожидался токен {kind}",
                        self.current.span,
                    )
                ]
            )

        return t

    def recover(self) -> None:
        while self.current.kind != "EOF":
            if self.current.kind in BinaryOperator or self.current.kind in (
                ",",
                ")",
            ):
                return

            self.take()

    def parse(self) -> Expr:
        result = self.expression(0)

        if self.current.kind != "EOF":
            self.issues.append(
                ParseIssue(
                    ParseIssueCode.TRAILING_EXPRESSION,
                    f"Лишний токен {self.current.value!r}",
                    self.current.span,
                )
            )

        if self.issues:
            raise ParseError(self.issues)

        return result

    def expression(self, min_prec: int) -> Expr:
        try:
            left = self.prefix()
        except ParseError as e:
            self.issues.extend(e.issues)

            error_span = e.issues[0].span
            left = Expr(ExprKind.ERROR, span=error_span)

            self.recover()

        while True:
            if self.current.kind in BinaryOperator:
                prec = BinaryOperator(self.current.kind).precedence

                if prec < min_prec:
                    break

                op = self.take()

                next_min_prec = (
                    prec
                    if op.kind
                    in (BinaryOperator.IMPLICATION, BinaryOperator.POW)
                    else prec + 1
                )

                right = self.expression(next_min_prec)

                left_span = left.span or op.span
                right_span = right.span or op.span
                if left_span is None or right_span is None:
                    break
                left = Expr(
                    ExprKind.BINARY,
                    BinaryOperator(op.kind),
                    [left, right],
                    Span(
                        left_span.start,
                        right_span.end,
                        left_span.line,
                        left_span.column,
                    ),
                )
                continue

            if self.current.kind in ("NUMBER", "IDENT", "("):
                prec = BinaryOperator.MUL.precedence

                if prec < min_prec:
                    break

                right = self.expression(prec + 1)

                left_span = left.span or right.span
                right_span = right.span or left_span
                if left_span is None or right_span is None:
                    break
                left = Expr(
                    ExprKind.BINARY,
                    BinaryOperator.MUL,
                    [left, right],
                    Span(
                        left_span.start,
                        right_span.end,
                        left_span.line,
                        left_span.column,
                    ),
                )
                continue

            break

        return left

    def prefix(self) -> Expr:
        t = self.take()

        if t.kind in UnaryOperator:
            value = self.expression(UnaryOperator(t.kind).precedence)

            return Expr(
                ExprKind.UNARY,
                UnaryOperator(t.kind),
                [value],
                Span(
                    t.span.start,
                    value.span.end,
                    t.span.line,
                    t.span.column,
                ),
            )

        if t.kind == "NUMBER":
            return Expr(ExprKind.NUMBER, t.value, [], t.span)

        if t.kind == "IDENT":
            if t.value in ("true", "false"):
                return Expr(ExprKind.BOOL, t.value == "true", [], t.span)

            if t.value in ("forall", "exists"):
                typ = self.expect("IDENT")

                if typ.value not in TYPES:
                    raise ParseError(
                        [
                            ParseIssue(
                                ParseIssueCode.QUANTIFIER_TYPE,
                                "Неизвестный тип переменной квантора",
                                typ.span,
                            )
                        ]
                    )

                name = self.expect("IDENT")
                self.expect(":")
                self.expect("(")

                body = self.expression(0)
                end = self.expect(")")

                return Expr(
                    ExprKind.QUANTIFIER,
                    t.value,
                    [
                        Expr(
                            ExprKind.BOUND_VARIABLE,
                            (typ.value, name.value),
                            [],
                            name.span,
                        ),
                        body,
                    ],
                    Span(
                        t.span.start,
                        end.span.end,
                        t.span.line,
                        t.span.column,
                    ),
                )

            if self.accept("("):
                if t.value not in BUILTINS:
                    raise ParseError(
                        [
                            ParseIssue(
                                ParseIssueCode.UNKNOWN_BUILTIN,
                                f"Неизвестная встроенная функция: {t.value}",
                                t.span,
                            )
                        ]
                    )
                args = []

                if self.current.kind != ")":
                    args.append(self.expression(0))

                    while self.accept(","):
                        args.append(self.expression(0))

                end = self.expect(")")

                return Expr(
                    ExprKind.CALL,
                    t.value,
                    args,
                    Span(
                        t.span.start,
                        end.span.end,
                        t.span.line,
                        t.span.column,
                    ),
                )

            return Expr(ExprKind.VARIABLE, t.value, [], t.span)

        if t.kind == "(":
            value = self.expression(0)
            end = self.expect(")")

            return replace(
                value,
                span=Span(
                    t.span.start,
                    end.span.end,
                    t.span.line,
                    t.span.column,
                ),
            )

        raise ParseError(
            [
                ParseIssue(
                    ParseIssueCode.EXPECTED_EXPRESSION,
                    "Ожидалось выражение",
                    t.span,
                )
            ]
        )


def parse(source: str) -> Program:
    return Parser(source).parse()
