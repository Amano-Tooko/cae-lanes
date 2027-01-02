import com.comsol.model.*;
import com.comsol.model.util.*;

public class Axial {
    private static final String prefix = "__OUT__/";
    private static final String stamp = "__STAMP__";

    public static void main(String[] args) {
        // COMSOL standalone libraries keep background threads after the API returns.
        try {
            run(args);
        } catch (Throwable error) {
            error.printStackTrace();
            System.exit(1);
        }
        System.exit(0);
    }

    private static void run(String[] args) throws Exception {
        ModelUtil.initStandalone(false);
        try {
            if ("prepare".equals(args[0])) prepare();
            else if ("extract".equals(args[0])) extract();
            else throw new IllegalArgumentException("stage");
        } finally {
            ModelUtil.clear();
        }
        System.out.println("PATCH|" + args[0] + " " + stamp);
    }

    private static void prepare() throws Exception {
        Model m = ModelUtil.create("Pocket");
        m.param().set("pocketstamp","1",stamp);
        m.label("Pocket_"+stamp+".mph");
        m.component().create("c",true);
        var c = m.component("c");
        c.geom().create("g",3);
        var g = c.geom("g");
        g.create("b","Block");
        g.feature("b").set("size",new double[]{.06,.02,.01});
        g.run();
        for (String side : new String[]{"left","right"}) {
            double x = side.equals("left") ? 0 : .06;
            c.selection().create(side,"Box");
            var s = c.selection(side);
            s.geom("g",2);
            s.set("entitydim",2);
            s.set("xmin",x-1.e-7);
            s.set("xmax",x+1.e-7);
            s.set("condition","inside");
            if(s.entities().length!=1) throw new IllegalStateException("support");
        }
        c.material().create("steel","Common");
        var p = c.material("steel").propertyGroup("def");
        p.set("youngsmodulus","200[GPa]");
        p.set("poissonsratio","0");
        p.set("density","7850[kg/m^3]");
        c.material("steel").selection().all();
        c.physics().create("solid","SolidMechanics","g");
        var solid = c.physics("solid");
        solid.create("fix","Fixed",2);
        solid.feature("fix").selection().named("left");
        solid.create("load","BoundaryLoad",2);
        solid.feature("load").selection().named("right");
        solid.feature("load").set("FperArea",new String[]{"__PA__[Pa]","0","0"});
        m.study().create("std");
        m.study("std").create("stat","Stationary");
        c.mesh().create("mesh1");
        c.mesh("mesh1").autoMeshSize(5);
        c.mesh("mesh1").run();
        m.save(prefix+"input_"+stamp+".mph");
    }

    private static void extract() throws Exception {
        Model m = ModelUtil.load("Pocket",prefix+"axial_"+stamp+".mph");
        if (!stamp.equals(m.param().descr("pocketstamp")) || m.sol("sol1").isEmpty())
            throw new IllegalStateException("wrong or empty result");
        System.out.println("PATCH|mesh "+m.component("c").mesh("mesh1").getNumElem());
        m.result().export().create("full","Data");
        var full = m.result().export("full");
        full.set("expr",new String[]{"u","v","w","solid.sx"});
        full.set("struct","sectionwise");
        full.set("filename",prefix+"bulk_"+stamp+".txt");
        full.run();
        m.result().numerical().create("tip","IntSurface");
        var tip = m.result().numerical("tip");
        tip.selection().named("right");
        tip.set("expr",new String[]{"u","1","solid.sx"});
        double[][] end = tip.getReal();
        System.out.println("PATCH|end "+end[0][0]+" "+end[1][0]+" "+end[2][0]);
        m.result().numerical().create("support","IntSurface");
        var support=m.result().numerical("support");
        support.selection().named("left");
        support.set("method","summation");
        support.set("expr",new String[]{"reacf(u)","reacf(v)","reacf(w)"});
        double[][] rf=support.getReal();
        System.out.println("PATCH|reaction "+rf[0][0]);
        int n=195;
        double[][] xyz=new double[3][n];
        for(int i=0;i<n;i++){
            xyz[0][i]=(i/15)*.005;
            xyz[1][i]=((i%15)/3)*.005;
            xyz[2][i]=(i%3)*.005;
        }
        m.result().numerical().create("samples","Interp");
        var s=m.result().numerical("samples");
        s.set("expr",new String[]{"u","v","w"});
        s.setInterpolationCoordinates(xyz);
        double[][][] u=s.getData();
        System.out.println("PATCH|support "+rf[0][0]+" "+rf[1][0]+" "+rf[2][0]);
        for(int i=0;i<n;i++) System.out.println("PATCH|u "+i+" "+u[0][0][i]+" "+u[1][0][i]+" "+u[2][0][i]);
    }
}
