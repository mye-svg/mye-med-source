export async function onRequest(){
  return new Response(JSON.stringify({items:[]}),{headers:{"content-type":"application/json","cache-control":"public, max-age=60","access-control-allow-origin":"*","x-content-type-options":"nosniff"}});
}
