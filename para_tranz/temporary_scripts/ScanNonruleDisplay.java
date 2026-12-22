import com.sun.source.tree.ClassTree;
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.ExpressionStatementTree;
import com.sun.source.tree.LiteralTree;
import com.sun.source.tree.MethodInvocationTree;
import com.sun.source.tree.MethodTree;
import com.sun.source.tree.NewClassTree;
import com.sun.source.tree.ReturnTree;
import com.sun.source.tree.StatementTree;
import com.sun.source.tree.Tree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.SourcePositions;
import com.sun.source.util.TreePath;
import com.sun.source.util.TreePathScanner;
import com.sun.source.util.Trees;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Base64;
import java.util.List;
import java.util.Locale;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaFileObject;
import javax.tools.ToolProvider;

/** Reads the six approved Java sources; it does not load or run game classes. */
public final class ScanNonruleDisplay {
    private record Anchor(String pkg, String method, String parameters, String parent) {}

    private static Anchor anchor(String name) {
        return switch (name) {
            case "FrontShieldGenerator", "OmniShieldEmitter", "SafetyOverrides" ->
                    new Anchor("data.hullmods", "getUnapplicableReason", "ShipAPI ship", "BaseHullMod");
            case "FortressShieldStats", "MicroBurnStats" ->
                    new Anchor("data.shipsystems.scripts", "getStatusData",
                            "int index,State state,float effectLevel", "BaseShipSystemScript");
            case "MissionDefinition" ->
                    new Anchor("data.missions.direstraits", "defineMission", "MissionDefinitionAPI api", "");
            default -> throw new IllegalStateException(name);
        };
    }

    private static void emit(Object... fields) {
        var encoder = Base64.getEncoder();
        System.out.println(String.join("\t", Arrays.stream(fields).map(value ->
                encoder.encodeToString(value.toString().getBytes(StandardCharsets.UTF_8))).toList()));
    }

    private static void require(boolean condition, String reason) {
        if (!condition) throw new IllegalStateException(reason);
    }

    private static void slot(Path path, CompilationUnitTree unit, SourcePositions pos,
                             Tree tree, String anchor) {
        if (!(tree instanceof LiteralTree literal) || !(literal.getValue() instanceof String text)) {
            throw new IllegalStateException("display operand must be a string literal: " + path);
        }
        emit(path, "slot", anchor, pos.getStartPosition(unit, literal), pos.getEndPosition(unit, literal), text);
    }

    private static void mission(Path path, CompilationUnitTree unit, SourcePositions pos, MethodTree method) {
        var steps = method.getBody().getStatements();
        var fleets = List.of(
                "api.initFleet(FleetSide.PLAYER, \"HSS\", FleetGoal.ESCAPE, false, 5);",
                "api.initFleet(FleetSide.ENEMY, \"TTS\", FleetGoal.ATTACK, true, 5);");
        require(steps.size() >= 6 && steps.subList(0, 2).stream().map(Object::toString).toList().equals(fleets),
                "mission fleet definition: " + path);
        for (int i = 2; i < 6; i++) {
            require(steps.get(i) instanceof ExpressionStatementTree, "mission top-level display call: " + path);
            var statement = (ExpressionStatementTree) steps.get(i);
            require(statement.getExpression() instanceof MethodInvocationTree, "mission display call: " + path);
            var call = (MethodInvocationTree) statement.getExpression();
            String expected = i < 4 ? "api.setFleetTagline" : "api.addBriefingItem";
            int index = i < 4 ? 1 : 0;
            require(call.getMethodSelect().toString().equals(expected) && call.getArguments().size() == index + 1,
                    "mission display call: " + path);
            if (i < 4) {
                require(call.getArguments().get(0).toString().equals(i == 2 ? "FleetSide.PLAYER" : "FleetSide.ENEMY"),
                        "mission fleet side: " + path);
            }
            slot(path, unit, pos, call.getArguments().get(index), i + ":" + expected);
        }
        var loss = steps.stream().map(StatementTree::toString)
                .filter(s -> s.startsWith("api.defeatOnShipLoss(")).toList();
        require(loss.equals(List.of("api.defeatOnShipLoss(\"ISS Black Star\");")), "mission defeat condition: " + path);
    }

    private static void scan(CompilationUnitTree unit, SourcePositions pos) {
        var path = Path.of(unit.getSourceFile().toUri());
        var name = path.getFileName().toString().replace(".java", "");
        var anchor = anchor(name);
        require(unit.getPackageName() != null && anchor.pkg().equals(unit.getPackageName().toString()), "package: " + path);
        require(unit.getTypeDecls().size() == 1 && unit.getTypeDecls().get(0) instanceof ClassTree, "class: " + path);
        var cls = (ClassTree) unit.getTypeDecls().get(0);
        var parent = cls.getExtendsClause() == null ? "" : cls.getExtendsClause().toString();
        require(cls.getSimpleName().contentEquals(name) && parent.equals(anchor.parent()), "class identity: " + path);
        var methods = cls.getMembers().stream().filter(m -> m instanceof MethodTree mt && mt.getName().contentEquals(anchor.method()))
                .map(m -> (MethodTree) m).toList();
        require(methods.size() == 1 && methods.get(0).getParameters().toString().equals(anchor.parameters()), "method: " + path);
        var selected = methods.get(0);
        emit(path, "method", selected);
        if (name.equals("MissionDefinition")) {
            require(cls.getImplementsClause().toString().equals("MissionDefinitionPlugin"), "mission interface: " + path);
            mission(path, unit, pos, selected);
            return;
        }
        // Fails even if the original ID check is removed without introducing a new literal.
        boolean isOmni = name.equals("OmniShieldEmitter");
        int[] frontemitterChecks = {0};
        new TreePathScanner<Void, Void>() {
            @Override
            public Void visitLiteral(LiteralTree node, Void unused) {
                if (!(node.getValue() instanceof String text)) return null;
                var enclosing = getCurrentPath().getParentPath();
                var use = enclosing.getLeaf();
                if (anchor.method().equals("getUnapplicableReason")) {
                    // A real hullmod ID, not a fourth display operand.
                    if (isOmni && text.equals("frontemitter")
                            && use.toString().equals("ship.getVariant().getHullMods().contains(\"frontemitter\")")) {
                        frontemitterChecks[0]++;
                        return null;
                    }
                    require(use instanceof ReturnTree r && r.getExpression() == node, "reason return: " + path);
                    slot(path, unit, pos, node, "direct string return");
                } else {
                    require(use instanceof NewClassTree n && n.getIdentifier().toString().equals("StatusData")
                            && n.getArguments().size() == 2 && n.getArguments().get(0) == node
                            && n.getArguments().get(1).toString().equals("false")
                            && enclosing.getParentPath().getLeaf() instanceof ReturnTree r && r.getExpression() == use,
                            "status return: " + path);
                    slot(path, unit, pos, node, "new StatusData(string, false)");
                }
                return null;
            }
        }.scan(TreePath.getPath(unit, selected), null);
        require(!isOmni || frontemitterChecks[0] == 1, "frontemitter guard: " + path);
    }

    public static void main(String[] args) throws Exception {
        var compiler = ToolProvider.getSystemJavaCompiler();
        var diagnostics = new DiagnosticCollector<JavaFileObject>();
        try (var files = compiler.getStandardFileManager(diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
            var task = (JavacTask) compiler.getTask(null, files, diagnostics, List.of("-proc:none"), null,
                    files.getJavaFileObjectsFromStrings(List.of(args)));
            var positions = Trees.instance(task).getSourcePositions();
            for (var unit : task.parse()) scan(unit, positions);
            require(diagnostics.getDiagnostics().stream().noneMatch(d -> d.getKind() == Diagnostic.Kind.ERROR),
                    diagnostics.getDiagnostics().toString());
        }
    }
}
