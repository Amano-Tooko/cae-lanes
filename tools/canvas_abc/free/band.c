// Symmetric positive definite matrix, upper band, diagonal first.
// Local bases and elimination of prescribed values are handled before this call.
extern unsigned char __heap_base;
#define API(name) __attribute__((export_name(#name)))
API(buffer) unsigned buffer(void){return ((unsigned)&__heap_base+7u)&~7u;}
// Solve additional right hand sides using the same factored upper band.
API(again) int again(int n,int b){
    if(n<1||n>9000||b<1||b>n||(unsigned)n*b>6400000u||
       buffer()+8u*n*(b+1)>__builtin_wasm_memory_size(0)*65536u)return -1;
    double *x=(double*)buffer(), *k=x+n;
    for(int i=0;i<n;i++){
        double *row=k+i*b;
        x[i]*=row[0];
        for(int j=1;j<b&&j+i<n;j++)x[i+j]-=x[i]*row[j];
    }
    for(int i=n-1;i>=0;i--){
        double *row=k+i*b;
        for(int j=1;j<b&&j+i<n;j++)x[i]-=x[i+j]*row[j];
        x[i]*=row[0];
        if(!__builtin_isfinite(x[i]))return 0;
    }
    return 1;
}
API(factor) int factor(int n,int b){
    if(n<1||n>9000||b<1||b>n||(unsigned)n*b>6400000u||
       buffer()+8u*n*(b+1)>__builtin_wasm_memory_size(0)*65536u)return -1;
    double *x=(double*)buffer(), *k=x+n;
    for(int i=0;i<n;i++){
        double *row=k+i*b;
        if(!(row[0]>0)||!__builtin_isfinite(row[0]))return 0;
        int end=b<n-i?b:n-i;
        double v=1./__builtin_sqrt(row[0]);
        row[0]=v;x[i]*=v;
        for(int j=1;j<end;j++)row[j]*=v;
        for(int j=1;j<end;j++){
            double w=row[j];
            if(w==0)continue;
            double *r=k+(i+j)*b;
            x[i+j]-=w*x[i];
            for(int a=j;a<end;a++)r[a-j]-=w*row[a];
        }
    }
    for(int i=n-1;i>=0;i--){
        double *row=k+i*b;
        for(int j=1;j<b&&j+i<n;j++)x[i]-=x[i+j]*row[j];
        x[i]*=row[0];
        if(!__builtin_isfinite(x[i]))return 0;
    }
    return 1;
}
