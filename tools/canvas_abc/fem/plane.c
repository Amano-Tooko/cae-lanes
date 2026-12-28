// CPS6, small strain plane stress. Units: mm, N, MPa. No WASI, imports or heap allocator.
// The worker owns the structured mesh. All assembly, solution and recovery use f64.
// 48 arc sectors x (36 base + 12 additional radial bands).
#define NMAX 9409
#define EMAX 4608
#define BMAX 394
#define API(name) __attribute__((export_name(#name)))
#define FIN(x) __builtin_isfinite(x)
typedef unsigned int uint;
static double xy[2*NMAX], u[2*NMAX], load[2*NMAX], internal[2*NMAX], ip[9*EMAX];
static uint conn[6*EMAX], fixed[2*NMAX];
extern unsigned char __heap_base;
API(address) void *address(int i) {
    switch (i) {
      case 0:return xy; case 1:return conn; case 2:return load;
      case 3:return u; case 4:return internal; case 5:return ip;
    }
    return 0;
}

// Local natural coordinates s=L2 and t=L3. Midsides are 12, 23, 31.
static double gradients(uint *nodes, double s, double t, double *dx, double *dy) {
    double a=1-s-t;
    double ds[6]={1-4*a,4*s-1,0,4*(a-s),4*t,-4*t};
    double dt[6]={1-4*a,0,4*t-1,-4*s,4*s,4*(a-t)};
    double xs=0,ys=0,xt=0,yt=0;
    for (int i=0;i<6;i++) {
        double *v=xy+2*nodes[i];
        xs+=v[0]*ds[i]; ys+=v[1]*ds[i]; xt+=v[0]*dt[i]; yt+=v[1]*dt[i];
    }
    double J=xs*yt-xt*ys;
    if (J>0) for (int i=0;i<6;i++) {
        dx[i]=(yt*ds[i]-ys*dt[i])/J;
        dy[i]=(xs*dt[i]-xt*ds[i])/J;
    }
    return J;
}

// Cholesky factor in upper band storage, RHS eliminated at the same time.
static int factor(int n,int b,double *K) {
    for (int i=0;i<n;i++) {
        double *row=K+i*b;
        if (!(row[0]>0) || !FIN(row[0]))return 0;
        int stop=n-i<b?n-i:b;
        double inv=1/__builtin_sqrt(row[0]);
        row[0]=inv;
        u[i]*=inv;
        for(int j=1;j<stop;j++)row[j]*=inv;
        for(int j=1;j<stop;j++) {
            double t=row[j];
            if(t==0)continue;
            double *r=row+j*b;
            u[i+j]-=t*u[i];
            for (int k=j;k<stop;k++)r[k-j]-=t*row[k];
        }
    }
    for(int i=n-1;i>=0;i--) {
        double *row=K+i*b;
        for(int j=1;j<b && i+j<n;j++)u[i]-=row[j]*u[i+j];
        u[i]*=row[0];
        if(!FIN(u[i]))return 0;
    }
    return 1;
}

API(solve) double solve(int nn,int ne,double E,double nu,double thick) {
    if(nn<=0 || nn>NMAX || ne<=0 || ne>EMAX || !(E>0 && thick>0 && nu>-1 && nu<.5))return -1;
    int n=nn*2,b=0;
    for (int i=0;i<n;i++) {
        if(!FIN(xy[i]) || !FIN(load[i]))return -1;
        fixed[i]=__builtin_fabs(xy[i])<1.e-7;
        internal[i]=0;
        u[i]=fixed[i]?0:load[i];
    }
    for (int e=0;e<ne;e++) {
        int lo=nn,hi=0;
        for(int j=0;j<6;j++) {
            int k=conn[e*6+j];
            if(k<0 || k>=nn)return -1;
            if(k<lo)lo=k;
            if(k>hi)hi=k;
        }
        if(2*(hi-lo+1)>b)b=2*(hi-lo+1);
    }
    if(b>BMAX)return -2;
    double *K=(double*)&__heap_base;
    int pages=(((uint)K+n*b*8+65535)>>16)-__builtin_wasm_memory_size(0);
    if(pages>0 && __builtin_wasm_memory_grow(0,pages)==(uint)-1)return -2;
    __builtin_memset(K,0,n*b*sizeof(double));
    for(int i=0;i<n;i++)if(fixed[i])K[i*b]=1;
    const double D=E/(1-nu*nu), G=E/(2*(1+nu));
    double minimum=1.e100;
    // Each generated triangle has at most one curved edge. Its determinant is
    // affine in the reference coordinates, so also check the three extrema.
    for(int e=0;e<ne;e++)for(int j=0;j<3;j++){
        double dx[6],dy[6];
        if(!(gradients(conn+6*e,j==1,j==2,dx,dy)>0))return -3;
    }
    for(int pass=0;pass<2;pass++) {
        for(int e=0;e<ne;e++) {
            uint *c=conn+6*e;
            for(int g=0;g<3;g++) {
                double x[6],y[6];
                double det=gradients(c,g==1?2./3:1./6,g==2?2./3:1./6,x,y);
                if(!(det>0) || !FIN(det))return -3;
                if(det<minimum)minimum=det;
                double w=det*thick/6;
                if(pass==0) {
                    for(int i=0;i<6;i++)for(int j=0;j<6;j++) {
                        int a=2*c[i],d=2*c[j];
                        if(d<a)continue;
                        if(!fixed[a] && !fixed[d])K[a*b+d-a]+=w*(D*x[i]*x[j]+G*y[i]*y[j]);
                        if(!fixed[a] && !fixed[d+1])K[a*b+d-a+1]+=w*(nu*D*x[i]*y[j]+G*y[i]*x[j]);
                        if(d>a && !fixed[a+1] && !fixed[d])K[(a+1)*b+d-a-1]+=w*(nu*D*y[i]*x[j]+G*x[i]*y[j]);
                        if(!fixed[a+1] && !fixed[d+1])K[(a+1)*b+d-a]+=w*(D*y[i]*y[j]+G*x[i]*x[j]);
                    }
                } else {
                    double xx=0,yy=0,xyg=0;
                    for(int i=0;i<6;i++){
                        double *v=u+2*c[i];
                        xx+=x[i]*v[0]; yy+=y[i]*v[1]; xyg+=y[i]*v[0]+x[i]*v[1];
                    }
                    double *p=ip+9*e+3*g;
                    p[0]=D*(xx+nu*yy); p[1]=D*(yy+nu*xx); p[2]=G*xyg;
                    for(int i=0;i<6;i++){
                        internal[2*c[i]]+=w*(x[i]*p[0]+y[i]*p[2]);
                        internal[2*c[i]+1]+=w*(y[i]*p[1]+x[i]*p[2]);
                    }
                }
            }
        }
        if(!pass && !factor(n,b,K))return -4;
    }
    return minimum;
}
