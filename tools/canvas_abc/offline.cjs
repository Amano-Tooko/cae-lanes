// Test-only process guard. Never part of the plugin or a user's profile.
const net = require('node:net')
const connect = net.Socket.prototype.connect
net.Socket.prototype.connect = function (...args) {
  const [opts] = net._normalizeArgs(args)
  if (!opts.path && (!['127.0.0.1', 'localhost', '::1'].includes(opts.host) || +opts.port === 32191)) {
    const error = Object.assign(new Error('External request disabled in isolated test'), {code:'ENETUNREACH'})
    process.nextTick(() => this.destroy(error))
    return this
  }
  return connect.apply(this, args)
}
