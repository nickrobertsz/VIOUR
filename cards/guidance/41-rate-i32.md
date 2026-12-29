The shader is missing `void main()`, so executable statements appear at global scope, causing both compiler errors.
Insert `void main() {` immediately before `uint i = gl_GlobalInvocationID.x;`.
Add a closing `}` after `o[i] = x;`.
Leave the bindings, push constants, and arithmetic unchanged.