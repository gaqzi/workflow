" The review window: the file above, read-only; a notes window below.
" Run by `review edit` through `vim -S`, with REVIEW_PYTHON, REVIEW_HELPER,
" REVIEW_ITEM, REVIEW_FILE, REVIEW_NOTES, REVIEW_THREAD, REVIEW_TOKEN and
" REVIEW_SEED set (the reply lines to seed the notes with, space separated). The
" helper is run as REVIEW_PYTHON REVIEW_HELPER, never through its shebang: the
" tab's PATH may hold no python3. Works in vim and nvim.
" At startup the helper's mark command runs; its output, when it succeeds, is
" written raw to the terminal. A failing mark marks nothing and never stops the
" review.
" When vim ends, whether or not mark printed anything, the helper's unmark output
" is written the same way, then the helper is told
" what the quit typed decided: saved, discarded, or abandoned when no quit was
" typed (hung up or killed).
" In the notes window Ctrl-D/U/E/Y scroll the file above, and + / - grow or shrink
" the notes window by 3 rows, keeping 3 rows for each window. gc in the notes
" window shows the pane that asked, through the helper's show command.

let s:save_cpo = &cpo
set cpo&vim

setlocal readonly nomodifiable

execute 'botright 10split ' . fnameescape($REVIEW_NOTES)
let s:seed = split($REVIEW_SEED, ' ')
let s:notes_lines = ['# ' . $REVIEW_THREAD, '']
for s:reply in s:seed
  call extend(s:notes_lines, [s:reply, ''])
endfor
call setline(1, s:notes_lines)
setlocal winfixheight
call cursor(empty(s:seed) ? 2 : 3, 1)
if !empty(s:seed)
  normal! $
endif
let s:notes_buffer = bufnr('%')
let s:outcome = 'abandoned'

function! s:Write() abort
  call writefile(getbufline(s:notes_buffer, 1, '$'), $REVIEW_NOTES)
  call setbufvar(s:notes_buffer, '&modified', 0)
  let s:outcome = 'saved'
  quitall!
endfunction

function! s:Quit(bang) abort
  if !a:bang && getbufvar(s:notes_buffer, '&modified')
    echohl ErrorMsg
    echomsg 'E37: No write since last change (add ! to override)'
    echohl None
    return
  endif
  let s:outcome = (!a:bang && filereadable($REVIEW_NOTES)) ? 'saved' : 'discarded'
  quitall!
endfunction

command! ReviewWrite call s:Write()
command! -bang ReviewQuit call s:Quit(<bang>0)

" a quit typed in either window ends the whole review
function! s:CommandEnter() abort
  if getcmdtype() !=# ':'
    return "\<CR>"
  endif
  let l:line = getcmdline()
  if l:line =~# '^\s*\%(q\%[uit]\|qa\%[ll]\|quita\%[ll]\)\s*$'
    return "\<C-u>ReviewQuit\<CR>"
  elseif l:line =~# '^\s*\%(q\%[uit]\|qa\%[ll]\|quita\%[ll]\)!\s*$'
    return "\<C-u>ReviewQuit!\<CR>"
  elseif l:line =~# '^\s*\%(wq\|x\%[it]\|exi\%[t]\|wqa\%[ll]\|xa\%[ll]\)!\=\s*$'
    return "\<C-u>ReviewWrite\<CR>"
  endif
  return "\<CR>"
endfunction

cnoremap <expr> <CR> <SID>CommandEnter()
nnoremap <silent> ZZ :ReviewWrite<CR>
nnoremap <silent> ZQ :ReviewQuit!<CR>

let s:resize_rows = 3
let s:min_rows = 3

" rows to move by: the step, or what is left above the minimum when that is less
function! s:RowsToMove(height) abort
  return max([0, min([s:resize_rows, a:height - s:min_rows])])
endfunction

function! s:ScrollTop(keys, count) abort
  let l:top = win_getid(1)
  call win_execute(l:top, 'execute "normal! ' . a:count . a:keys . '"')
endfunction

function! s:ScrollTopHalfPage(keys) abort
  call s:ScrollTop(a:keys, winheight(1) / 2)
endfunction

function! s:ResizeNotes(direction) abort
  let l:donor = a:direction ># 0 ? winheight(1) : winheight(0)
  let l:rows = s:RowsToMove(l:donor)
  if l:rows > 0
    execute 'resize ' . (winheight(0) + a:direction * l:rows)
  endif
  setlocal winfixheight
endfunction

nnoremap <buffer> <silent> <C-d> :call <SID>ScrollTopHalfPage("\<lt>C-d>")<CR>
nnoremap <buffer> <silent> <C-u> :call <SID>ScrollTopHalfPage("\<lt>C-u>")<CR>
nnoremap <buffer> <silent> <C-e> :call <SID>ScrollTop("\<lt>C-e>", 1)<CR>
nnoremap <buffer> <silent> <C-y> :call <SID>ScrollTop("\<lt>C-y>", 1)<CR>
nnoremap <buffer> <silent> + :call <SID>ResizeNotes(1)<CR>
nnoremap <buffer> <silent> - :call <SID>ResizeNotes(-1)<CR>

function! s:ShowAsker() abort
  let l:output = system(shellescape($REVIEW_PYTHON) . ' ' . shellescape($REVIEW_HELPER) . ' show ' . shellescape($REVIEW_ITEM))
  if v:shell_error
    echohl ErrorMsg
    echomsg substitute(l:output, '\n\+$', '', '')
    echohl None
  endif
endfunction

nnoremap <buffer> <silent> gc :call <SID>ShowAsker()<CR>

" the helper's output is a terminal escape sequence: write it raw, not into the buffer
function! s:WriteRaw(text) abort
  if exists('*echoraw')
    call echoraw(a:text)
  else
    call chansend(v:stderr, a:text)
  endif
endfunction

function! s:Mark() abort
  let l:output = system(shellescape($REVIEW_PYTHON) . ' ' . shellescape($REVIEW_HELPER) . ' mark ' . shellescape($REVIEW_ITEM))
  if v:shell_error || l:output ==# ''
    return
  endif
  call s:WriteRaw(l:output)
endfunction

function! s:Unmark() abort
  call s:WriteRaw(system(shellescape($REVIEW_PYTHON) . ' ' . shellescape($REVIEW_HELPER) . ' unmark ' . shellescape($REVIEW_ITEM)))
endfunction

function! s:End() abort
  call s:Unmark()
  let l:output = system(shellescape($REVIEW_PYTHON) . ' ' . shellescape($REVIEW_HELPER) . ' end '
        \ . shellescape($REVIEW_ITEM) . ' ' . s:outcome)
  " A dying vim (SIGHUP) has no terminal to prompt on; the helper recorded the failure.
  if v:shell_error && !(exists('v:dying') && v:dying)
    let l:prompt = substitute(l:output, '\n\+$', '', '')
    if l:prompt !~# 'Enter to close\.$'
      let l:prompt .= ' Enter to close.'
    endif
    call input(l:prompt . ' ')
  endif
endfunction

augroup review
  autocmd!
  autocmd VimLeavePre * call s:End()
augroup END

call s:Mark()

let &cpo = s:save_cpo
unlet s:save_cpo
