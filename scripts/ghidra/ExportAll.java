// Post-analysis: write decompiled C for every function, and every defined string with the
// functions that reference it, to the folder given as the script argument.
// @category STM32
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Data;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.Reference;

import java.io.File;
import java.io.PrintWriter;

public class ExportAll extends GhidraScript {
    @Override
    public void run() throws Exception {
        File out = new File(getScriptArgs()[0]);
        out.mkdirs();
        DecompInterface decomp = new DecompInterface();
        decomp.openProgram(currentProgram);
        try (PrintWriter c = new PrintWriter(new File(out, "decompiled.c"), "UTF-8")) {
            for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
                DecompileResults r = decomp.decompileFunction(f, 120, monitor);
                c.println("// ===== " + f.getName() + " @ " + f.getEntryPoint());
                c.println(r.decompileCompleted() ? r.getDecompiledFunction().getC()
                    : "// decompile failed: " + r.getErrorMessage());
            }
        }
        try (PrintWriter s = new PrintWriter(new File(out, "strings.txt"), "UTF-8")) {
            for (Data d : currentProgram.getListing().getDefinedData(true)) {
                if (!d.hasStringValue()) continue;
                StringBuilder refs = new StringBuilder();
                for (Reference ref : getReferencesTo(d.getAddress())) {
                    Function f = getFunctionContaining(ref.getFromAddress());
                    refs.append(' ').append(f == null ? ref.getFromAddress().toString()
                        : f.getName());
                }
                s.println(d.getAddress() + "\t" + d.getDefaultValueRepresentation() + "\t<-"
                    + refs);
            }
        }
        println("exported to " + out);
    }
}
