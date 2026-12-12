S.render.fps=24;S.frame_start=1;S.frame_end=289
# Two decorrelated helical sampling paths in 4D noise, stationary at the oil, rolling upwards
def flow(m,n,pt,rate,period,amp,offset,sc,x,y):
    link=m.node_tree.links.new
    def node(k,l,h):
        a=m.node_tree.nodes.new('ShaderNode'+k);a.location=(x+l,y+h);return a
    def op(op,v,b,l,h):
        a=node('Math',l,h);a.operation=op;link(v,a.inputs[0]);a.inputs[1].default_value=b;return a.outputs[0]
    xyz=node('SeparateXYZ',0,0);link(pt,xyz.inputs[0])
    z=op('MULTIPLY',xyz.outputs[2],tau*period,180,0)
    ph=node('Math',357,0);ph.operation='ADD';link(z,ph.inputs[0])
    # Use identical phase values at each end, with a constant phase velocity.
    for i in range(289):
        ph.inputs[1].default_value=offset-rate*tau*i/288
        ph.inputs[1].keyframe_insert('default_value',frame=i+1)
    a=op('MULTIPLY',op('COSINE',ph.outputs[0],0,523,70),amp,689,70)
    b=op('MULTIPLY',op('SINE',ph.outputs[0],0,523,-143),amp*.94,689,-143)
    cmb=node('CombineXYZ',876,183)
    for i,k in enumerate([xyz.outputs[0],xyz.outputs[1],a]):link(k,cmb.inputs[i])
    link(cmb.outputs[0],n.inputs['Vector']);link(b,n.inputs['W'])
    n.inputs['Scale'].default_value=sc
