"""Structural evidence: production call -> observed assertion. No status promotion.

AST dependency is necessary evidence, not a semantic proof of arbitrary prose;
the requirement is reviewed separately and discovery executes the actual test.
"""
import ast
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def canonical(name):
    parts=name.split('.')
    if len(parts)>1 and parts[0]=='factory' and (len(parts)>2 or (ROOT/(parts[1]+'.py')).is_file() or (ROOT/parts[1]).is_dir()):return name[8:]
    return name

def tree_for(module):
    path=ROOT/(canonical(module).replace('.','/')+'.py')
    if not path.resolve().is_relative_to(ROOT) or not path.is_file():raise ValueError('local module missing: '+module)
    return ast.parse(path.read_text(encoding='utf-8-sig'))

def imports(*trees):
    names={}
    for tree in trees:
        for n in ast.walk(tree):
            if isinstance(n,ast.Import):
                for a in n.names:names[a.asname or a.name]=canonical(a.name)
            if isinstance(n,ast.ImportFrom):
                for a in n.names:names[a.asname or a.name]=canonical((n.module+'.' if n.module else '')+a.name)
    return names

def qualified(node,names):
    if isinstance(node,ast.Name):return names.get(node.id,node.id)
    if isinstance(node,ast.Attribute):return qualified(node.value,names)+'.'+node.attr
    return ''

def executable_nodes(node):
    yield node
    for child in ast.iter_child_nodes(node):
        if isinstance(child,(ast.FunctionDef,ast.AsyncFunctionDef,ast.Lambda,ast.ClassDef)):continue
        yield from executable_nodes(child)

def key(node):return ast.dump(node,include_attributes=False)

def check(row):
    errors=[];impl=row.get('implementation',{});functions=impl.get('functions',[]);evidence=row.get('evidence')
    if not functions or not isinstance(evidence,list) or not evidence:return ['implemented needs functions and concrete evidence assertions']
    for fn in functions:
        try:
            module,name=canonical(fn).rsplit('.',1);tree=tree_for(module)
            if not any(isinstance(n,ast.FunctionDef) and n.name==name for n in tree.body):raise ValueError('production function missing: '+fn)
        except (ValueError,SyntaxError,OSError) as exc:errors.append(str(exc))
    for e in evidence:
        try:
            if set(e)!={'test','function','assertion','observes','requirement'} or not all(isinstance(v,str) and v.strip() for v in e.values()):raise ValueError('evidence schema/requirement invalid')
            if e['function'] not in functions or e['test'] not in impl.get('tests',[]):raise ValueError('evidence is not bound to implementation')
            module,cls,method=e['test'].rsplit('.',2);tree=tree_for(module)
            c=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==cls)
            test=next(n for n in c.body if isinstance(n,ast.FunctionDef) and n.name==method and n.name.startswith('test_'))
            names=imports(tree,test);nodes=list(executable_nodes(test));fn=canonical(e['function'])
            helpers={n.name:n for n in c.body if isinstance(n,ast.FunctionDef) and not n.name.startswith('test_')}
            def calls_target(n,seen=()):
                if isinstance(n,ast.Call):
                    call=qualified(n.func,names)
                    if call==fn:return True
                    if call.startswith('self.') and call[5:] in helpers and call not in seen:
                        return any(calls_target(x,seen+(call,)) for x in executable_nodes(helpers[call[5:]]))
                return False
            if not any(calls_target(n) for n in nodes):raise ValueError('test does not call declared implementation')
            invocations=[n for n in nodes if calls_target(n)]
            input_nodes=[a for n in invocations for a in n.args]
            input_names={a.id for a in input_nodes if isinstance(a,ast.Name)}
            input_nodes += [n.value for n in nodes if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in input_names for t in n.targets)]
            effect_roots={key(a) for arg in input_nodes for a in ast.walk(arg)
                          if isinstance(a,(ast.Name,ast.Attribute)) and ast.unparse(a).split('.')[-1] in ('state','out','bdir','path','file')}
            first_call=min(n.lineno for n in invocations)
            for n in nodes:
                if isinstance(n,ast.Call) and qualified(n.func,names).endswith(('patch','patch.object')):
                    args=n.args
                    if args and isinstance(args[0],ast.Constant) and canonical(str(args[0].value))==fn:raise ValueError('declared implementation is mocked')
                    if len(args)>1 and isinstance(args[1],ast.Constant) and qualified(args[0],names)+'.'+str(args[1].value)==fn:raise ValueError('declared implementation is mocked')
            claimed=ast.parse(e['assertion']).body
            if len(claimed)!=1:raise ValueError('one assertion per evidence entry required')
            assertion=claimed[0]
            valid=isinstance(assertion,ast.Assert) or (isinstance(assertion,ast.Expr) and isinstance(assertion.value,ast.Call) and qualified(assertion.value.func,names).startswith('self.assert'))
            if not valid:raise ValueError('evidence must be an assert')
            found=next((n for n in nodes if key(n)==key(assertion)),None)
            if found is None:raise ValueError('claimed assertion absent from test body')
            observed=ast.parse(e['observes'],mode='eval').body
            if not any(key(n)==key(observed) for n in ast.walk(found)):raise ValueError('observed value not in assertion')
            tainted=set()
            def depends(n):
                for x in executable_nodes(n):
                    if calls_target(x) or isinstance(x,ast.Name) and x.id in tainted:return True
                    # File effects count only when a later read uses an explicit
                    # output root passed to the actual production invocation.
                    if isinstance(x,ast.Call) and x.lineno>first_call and qualified(x.func,names).endswith('read_json') and any(key(v) in effect_roots for a in x.args for v in ast.walk(a)):return True
                return False
            for n in nodes:
                if getattr(n,'lineno',0)>found.lineno:continue
                targets=[];value=None
                if isinstance(n,ast.Assign):targets=n.targets;value=n.value
                elif isinstance(n,ast.AnnAssign):targets=[n.target];value=n.value
                elif isinstance(n,(ast.For,ast.comprehension)):targets=[n.target];value=n.iter
                if value is not None:
                    linked=depends(value)
                    assigned={x.id for t in targets if isinstance(t,(ast.Name,ast.Tuple,ast.List))
                              for x in ast.walk(t) if isinstance(x,ast.Name)}
                    # A result overwritten with a fixture is no longer evidence.
                    tainted.difference_update(assigned)
                    if linked:tainted.update(assigned)
            if not depends(observed):raise ValueError('asserted value unrelated to implementation result')
        except (ValueError,StopIteration,SyntaxError,OSError,KeyError,TypeError) as exc:errors.append(str(exc) or 'test/evidence missing')
    if set(functions)-{e.get('function') for e in evidence if isinstance(e,dict)}:errors.append('implementation function has no assertion evidence')
    from lesson_contracts import FIX2
    for required in FIX2.get(row.get('id'),[]):
        if not any(e.get('test')==required['test'] and e.get('function')==required['function']
                   and e.get('assertion')==required['assertion'] and e.get('observes')==required['observes'] for e in evidence):
            errors.append('reviewed behavioral contract missing: '+required['requirement'])
    return errors
