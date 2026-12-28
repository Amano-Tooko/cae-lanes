// Replacement JS adapters for the pinned occt-import-js 0.0.23 Emscripten glue.
// Avoid dynamic code evaluation in the local viewer. The WASM module is unchanged.
function craftInvokerFunction(name, types, cls, invoke, target, asyncCall) {
  if (asyncCall || cls !== null || types[1] !== null) throwBindingError('Unsupported STEP binding')
  const params = types.slice(2)
  return createNamedFunction(name, function (...values) {
    const dtors = usesDestructorStack(types) ? [] : null
    const args = params.map((p,i) => p.toWireType(dtors, values[i]))
    const value = invoke(target, ...args)
    if (dtors) runDestructors(dtors)
    else params.forEach((p,i) => p.destructorFunction?.(args[i]))
    if (types[0].name !== 'void') return types[0].fromWireType(value)
  })
}
// emval callbacks
var __emval_get_method_caller = (count, list, kind) => {
  const [result,...params] = emval_lookupTypes(count, list)
  return emval_addMethodCaller((obj, fn, dtor, address) => {
    const values = params.map(p => {
      const arg = p.readValueFromPointer(address)
      address += p.argPackAdvance
      return arg
    })
    const value = kind === 1 ? new fn(...values) : fn.apply(obj, values)
    if (!result.isVoid) return emval_returnValue(result, dtor, value)
  })
};
