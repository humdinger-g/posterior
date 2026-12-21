import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {BrowserProvider,ContractFactory,ZeroHash} from 'ethers'
import ganache from 'ganache'
import solc from 'solc'

const sources=Object.fromEntries(['BranchBook.sol','MockV2.sol'].map(file=>
  [file,{content:readFileSync(new URL(file,import.meta.url),'utf8')}]))
const result=JSON.parse(solc.compile(JSON.stringify({language:'Solidity',sources,
  settings:{evmVersion:'shanghai',optimizer:{enabled:true},viaIR:true,
    outputSelection:{'*':{'*':['abi','evm.bytecode.object']}}}})))
assert.deepEqual(result.errors?.filter(e=>e.severity==='error')??[],[])

export async function makeChain(){
  const rpc=ganache.provider({logging:{quiet:true}})

  const provider=new BrowserProvider(rpc,undefined,{cacheTimeout:-1})
  provider.pollingInterval=30
  const maker=await provider.getSigner(0), trader=await provider.getSigner(1)
  async function deploy(name,...args){
    const c=result.contracts[name+'.sol'][name]
    const deployed=await new ContractFactory(c.abi,c.evm.bytecode.object,maker).deploy(...args)
    return deployed.waitForDeployment()
  }
  const ledger=await deploy('MockV2')
  const book=await deploy('BranchBook',ledger,ledger,ledger)
  return {rpc,provider,maker,trader,book,ledger}
}
