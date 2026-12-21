import {createInterface} from 'node:readline'
import {toBeHex} from 'ethers'
import {makeChain} from './local.mjs'

import {createServer} from 'node:http'
const readOnly=new Set(['eth_blockNumber','eth_getLogs','eth_getBlockByNumber','eth_call'])
const reader=createServer(async (req,res)=>{
  try {
    if(req.method!=='POST'||req.headers.origin||!req.headers['content-type']?.startsWith('application/json'))throw Error()
    let body=''
    for await(const part of req){body+=part;if(body.length>4096)throw Error()}
    const {method,params}=JSON.parse(body)
    if(!readOnly.has(method))throw Error()
    const result=await chain.rpc.request({method,params})
    res.end(JSON.stringify({result}))
  }catch{res.writeHead(400);res.end()}
})
await new Promise(resolve=>reader.listen(0,'127.0.0.1',resolve))

let chain, now, people, offers, holdings, resolved, nonce
const send=async tx=>(await tx).wait()
const atom=10000n
const asTarget=n=>toBeHex(n,31)
async function reset(){
  if(chain) await chain.rpc.disconnect()
  chain=await makeChain()
  const {provider,ledger,book}=chain
  now=(await provider.getBlock('latest')).timestamp
  people=[]
  offers=new Map()
  holdings=new Map()
  resolved=new Map()
  nonce=0
  for(let i=0;i<6;i++){
    const signer=await provider.getSigner(i)
    people.push(signer)
    await send(ledger.connect(signer).setApprovalForAll(book,true))
  }
  return {rpcPort:reader.address().port,book:book.target,accounts:people.map(p=>p.address),start:now}
}

async function action(r){
  if(r.op==='init')return reset()
  if(r.op==='time')return (await chain.provider.getBlock('latest')).timestamp
  const {ledger,book,provider,rpc}=chain
  const trader=people[0]
  if(r.op==='post'){
    const maker=people[r.uid]
    const target=asTarget(r.a)
    const parent=256*r.b+r.branch
    const expiry=now+86400
    await send(ledger.mint(maker,parent,BigInt(r.lots)*atom))
    const tx=await send(book.connect(maker).post(r.round,target,parent,r.bid,r.ask,r.lots,expiry))
    const ev=tx.logs.map(x=>book.interface.parseLog(x)).find(e=>e?.name==='Posted').args
    const id=Number(ev[0])
    const offer={id, maker:ev[1],round:ev[2],target:ev[3],parent:Number(ev[4]),bid:Number(ev[5]),
      ask:Number(ev[6]),lots:Number(ev[7]),expiry:Number(ev[8]),tx:tx.hash,block:tx.blockNumber}
    offers.set(id,offer)
    return offer
  }
  if(r.op==='take'){
    const o=offers.get(r.id)
    const cost=r.lots*(r.yes?o.ask:10000-o.bid)
    const child=await book.child(o.parent,o.target,r.yes)
    await send(ledger.mint(trader,o.parent,cost))
    const tx=await send(book.connect(trader).take(o.id,r.yes,r.lots,r.maxCost))
    const fill=tx.logs.map(x=>book.interface.parseLog(x)).find(e=>e?.name==='Filled').args
    holdings.set(child,{a:Number(BigInt(o.target)),b:Math.floor(o.parent/256)})
    return {tx:tx.hash,cost:Number(fill[4]),id:Number(fill[0]),child:child.toString(),
      balance:Number(await ledger.balance(trader,child)),lots:Number(fill[3]),yes:fill[2]}
  }
  if(r.op==='close'){
    await rpc.request({method:'evm_increaseTime',params:[86401]})
    await rpc.request({method:'evm_mine',params:[]})
    const end=(await provider.getBlock('latest')).timestamp
    const evidence=[]
    for(const ev of await book.queryFilter(book.filters.Posted())){
      const id=Number(ev.args[0])
      const state=await book.quotes(id)
      const block=await provider.getBlock(ev.blockNumber)
      const fills=await book.queryFilter(book.filters.Filled(id))
      const used=[0,0]
      for(const f of fills)used[f.args[2]?0:1]+=Number(f.args[3])
      evidence.push({...offers.get(id),opened:block.timestamp,end,used,
        left:[Number(state.yesLeft),Number(state.noLeft)]})

    }
    return evidence
  }
  if(r.op==='release'){
    for(const id of offers.keys()){
      const q=await book.quotes(id)
      if(q.yesLeft+q.noLeft>0n)await send(book.release(id))
    }
    return true
  }
  if(r.op==='resolve'){
    for(const [key,value] of Object.entries(r.results)){
      const n=Number(key)
      if(!resolved.has(n)){
        await send(ledger.resolve(256*n,value))
        resolved.set(n,value)
      }else if(resolved.get(n)!==value)throw Error('conflicting outcome')
    }
    const receipts=[]
    for(const [child,{a,b}] of holdings){
      if(!resolved.has(a)||!resolved.has(b))continue
      const before=await ledger.cash(trader)
      const tx=await send(ledger.redeem(child))
      receipts.push({child:child.toString(),tx:tx.hash,payout:Number(await ledger.cash(trader)-before)})
      holdings.delete(child)
    }
    return receipts
  }
  throw Error('unsupported action')
}
for await (const line of createInterface({input:process.stdin})){
  try{console.log(JSON.stringify({data:await action(JSON.parse(line))}))}
  catch(e){console.log(JSON.stringify({error:e.shortMessage||e.message}))}
}
if(chain)await chain.rpc.disconnect()

reader.close()
