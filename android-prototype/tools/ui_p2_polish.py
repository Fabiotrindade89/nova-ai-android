"""NOVA Android: small, text-node-only display fixes.

Applied after the Android-specific routing, resilience and P0/P1 UI
transformations. This leaves the standalone Termux web UI unchanged.
"""
from __future__ import annotations


def _once(html: str, old: str, new: str) -> str:
    count = html.count(old)
    if count != 1:
        raise ValueError(f"Expected one Android P2 UI anchor, got {count}: {old[:65]}")
    return html.replace(old, new, 1)


def adapt_p2_ui(html: str) -> str:
    """Fix duplicated uncertain-delivery wording and safe simple math only."""
    html = _once(
        html,
        "function novaInline(input) {",
        r"""function novaSimpleMath(expression){
 const value=String(expression);
 // Only simple explicit exponents/subscripts; no external math scripts.
 if(value.length>120 ||
    !/[A-Za-z0-9][\^_](?:\{[A-Za-z0-9+-]{1,12}\}|[A-Za-z0-9])/.test(value))
   return null;
 const node=document.createElement('span');node.className='nova-math';
 const marker=/([\^_])(\{[A-Za-z0-9+-]{1,12}\}|[A-Za-z0-9])/g;
 let match,last=0;
 while((match=marker.exec(value))!==null){
   if(match.index>last)node.append(document.createTextNode(value.slice(last,match.index)));
   const child=document.createElement(match[1]==='^'?'sup':'sub');
   child.textContent=match[2].startsWith('{')?match[2].slice(1,-1):match[2];
   node.append(child);last=marker.lastIndex;
 }
 if(last<value.length)node.append(document.createTextNode(value.slice(last)));
 return node;
}
function novaInline(input) {""",
    )
    # Group numbers 1..14 belong to the original restricted Markdown parser.
    # Keep that precedence (including backtick code) and add only math at 15..18.
    html = _once(
        html,
        r"|(_([^_\n]+)_)/g;",
        r"|(_([^_\n]+)_)|(\$([A-Za-z0-9][A-Za-z0-9=()+^_{}.\-]{0,119})\$)|(\\\(([^()\n]{1,120})\\\))/g;",
    )
    html = _once(
        html,
        """    else if(match[11]||match[13]){element=document.createElement('em');element.append(novaInline(match[12]||match[14]))}
    if(element)fragment.append(element);""",
        """    else if(match[11]||match[13]){element=document.createElement('em');element.append(novaInline(match[12]||match[14]))}
    else if(match[15]||match[17]){
      element=novaSimpleMath(match[15]?match[16]:match[18])||
        document.createTextNode(match[0]);
    }
    if(element)fragment.append(element);""",
    )
    html = _once(
        html,
        "function showChatDeliveryUnknown(error){",
        r"""// Backend transport errors sometimes already include a possible-charge
// warning. Preserve uncertainty, but never repeat it or add a double period.
function novaDeliveryUnknownText(detail){
 const original=String(detail||'Falha de comunicação').trim();
 const normalized=original.replace(/[.!?]+\s*$/,'')+'.';
 const billingAlreadyMentioned=/(?:\bcobrad[ao]s?\b|\bcobrança\b|OpenRouter Activity)/i.test(normalized);
 return 'Não foi possível confirmar o resultado deste envio: '+normalized+
   (billingAlreadyMentioned?'':' A operação pode ter sido processada e cobrada; confirma em OpenRouter Activity.')+
   ' A NOVA não repetiu o pedido. Verifica o histórico antes de voltar a enviar.';
}
function showChatDeliveryUnknown(error){""",
    )
    html = _once(
        html,
        """ const node=message('system','Não foi possível confirmar o resultado deste envio: '+detail+
   '. A operação pode ter sido processada e cobrada. A NOVA não repetiu o pedido. Verifica o histórico antes de voltar a enviar.');""",
        """ const node=message('system',novaDeliveryUnknownText(detail));""",
    )
    return html
