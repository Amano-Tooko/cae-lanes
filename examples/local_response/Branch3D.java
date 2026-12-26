import com.comsol.model.*;
import com.comsol.model.util.*;

public class Branch3D {
  static Model m;
  static void info(String msg) { System.out.println("SBH|"+msg); }

  static void boundary(String id, double lo, double hi, double top) {
    m.component("c").selection().create(id,"Box");
    var s=m.component("c").selection(id);
    s.geom("g",2);
    s.set("entitydim",2);
    s.set("xmin",lo);
    s.set("xmax",hi);
    s.set("ymax",top);
    s.set("condition","inside");
    info(id+"="+s.entities().length);
    if(s.entities().length<1 || (!id.equals("wall") && s.entities().length!=1))
      throw new IllegalStateException("bad selection");
  }

  public static void main(String[] args) throws Exception {
    String out="__OUT__/";
    double L=__L__, H=__H__, W=__W__;
    double[] radii={__R__}, heights={__DY__};
    m=ModelUtil.create("SBH");
    m.component().create("c",true);
    var c=m.component("c");
    c.geom().create("g",3);
    var g=c.geom("g");
    g.create("line","Block");
    g.feature("line").set("size",new double[]{L,H,W});
    g.feature("line").set("pos",new double[]{0,0,-W/2});
    String[] inputs=new String[radii.length+1];
    inputs[0]="line";
    double y=0;
    for(int i=0;i<radii.length;i++) {
      String tag="part"+i;
      inputs[i+1]=tag;
      g.create(tag,"Cylinder");
      g.feature(tag).set("r",radii[i]);
      g.feature(tag).set("h",heights[i]);
      g.feature(tag).set("axis",new double[]{0,-1,0});
      g.feature(tag).set("pos",new double[]{L/2,-y,0});
      y+=heights[i];
    }
    g.create("join","Union");
    g.feature("join").selection("input").set(inputs);
    g.feature("join").set("intbnd",false);
    g.run();
    info("domains="+g.getNDomains()+" faces="+g.getNBoundaries());
    if(g.getNDomains()!=1) throw new IllegalStateException("disconnected");
    boundary("up",-.001,.001,1);
    boundary("down",L-.001,L+.001,1);
    boundary("wall",L/2-.034,L/2+.034,.00001);
    c.material().create("air","Common");
    c.material("air").propertyGroup("def").set("soundspeed","__SPEED__[m/s]");
    c.material("air").propertyGroup("def").set("density","__RHO__[kg/m^3]");
    c.material("air").selection().all();
    c.physics().create("a","PressureAcoustics","g");
    var a=c.physics("a");
    a.create("in","Pressure",2);
    a.feature("in").selection().named("up");
    a.feature("in").set("p0","1[Pa]");
    a.create("out","PlaneWaveRadiation",2);
    a.feature("out").selection().named("down");
    a.create("loss","Impedance",2);
    a.feature("loss").selection().named("wall");

    a.feature("loss").set("Zn","__Z__[Pa*s/m]");
    m.study().create("study");
    m.study("study").create("freq","Frequency");
    m.study("study").feature("freq").set("plist","__F__");
    c.mesh().create("mesh1");
    c.mesh("mesh1").autoMeshSize(__MESH__);
    c.mesh("mesh1").run();
    info("mesh="+c.mesh("mesh1").getNumElem());
    m.study("study").run();
    info("solved");
    m.result().export().create("data","Data");
    var ex=m.result().export("data");
    ex.set("expr",new String[]{"real(acpr.p_t)","imag(acpr.p_t)"});
    ex.set("struct","sectionwise");
    ex.set("filename",out+"volume.txt");
    ex.run();
    m.result().numerical().create("walls","IntSurface");
    var power=m.result().numerical("walls");
    power.selection().named("wall");
    power.set("expr",new String[]{"abs(acpr.p_t)^2","1"});
    double[][] integral=power.getReal();
    for(int i=0;i<integral[0].length;i++) {
      info("integral "+i+" "+integral[0][i]+" "+integral[1][i]);
    }
    m.save(out+"Branch3D.mph");
    info("done");
  }
}
