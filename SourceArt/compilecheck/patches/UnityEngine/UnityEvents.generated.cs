// Hand-written replacement for code that Unity generates at build time from a template
// (UnityEvent_0.cs .. UnityEvent_4.cs, UnityAction.cs); it is not part of the UnityCsReference tree.
using System;
using System.Reflection;
using UnityEngine.Scripting;

namespace UnityEngine.Events
{
    public delegate void UnityAction();
    public delegate void UnityAction<T0>(T0 arg0);
    public delegate void UnityAction<T0, T1>(T0 arg0, T1 arg1);
    public delegate void UnityAction<T0, T1, T2>(T0 arg0, T1 arg1, T2 arg2);
    public delegate void UnityAction<T0, T1, T2, T3>(T0 arg0, T1 arg1, T2 arg2, T3 arg3);

    [Serializable]
    public class UnityEvent : UnityEventBase
    {
        [RequiredByNativeCode]
        public UnityEvent() { }
        public void AddListener(UnityAction call) { }
        public void RemoveListener(UnityAction call) { }
        protected override MethodInfo FindMethod_Impl(string name, Type targetObjType) { throw null; }
        internal override BaseInvokableCall GetDelegate(object target, MethodInfo theFunction) { throw null; }
        public void Invoke() { }
    }

    [Serializable]
    public class UnityEvent<T0> : UnityEventBase
    {
        [RequiredByNativeCode]
        public UnityEvent() { }
        public void AddListener(UnityAction<T0> call) { }
        public void RemoveListener(UnityAction<T0> call) { }
        protected override MethodInfo FindMethod_Impl(string name, Type targetObjType) { throw null; }
        internal override BaseInvokableCall GetDelegate(object target, MethodInfo theFunction) { throw null; }
        public void Invoke(T0 arg0) { }
    }

    [Serializable]
    public class UnityEvent<T0, T1> : UnityEventBase
    {
        [RequiredByNativeCode]
        public UnityEvent() { }
        public void AddListener(UnityAction<T0, T1> call) { }
        public void RemoveListener(UnityAction<T0, T1> call) { }
        protected override MethodInfo FindMethod_Impl(string name, Type targetObjType) { throw null; }
        internal override BaseInvokableCall GetDelegate(object target, MethodInfo theFunction) { throw null; }
        public void Invoke(T0 arg0, T1 arg1) { }
    }

    [Serializable]
    public class UnityEvent<T0, T1, T2> : UnityEventBase
    {
        [RequiredByNativeCode]
        public UnityEvent() { }
        public void AddListener(UnityAction<T0, T1, T2> call) { }
        public void RemoveListener(UnityAction<T0, T1, T2> call) { }
        protected override MethodInfo FindMethod_Impl(string name, Type targetObjType) { throw null; }
        internal override BaseInvokableCall GetDelegate(object target, MethodInfo theFunction) { throw null; }
        public void Invoke(T0 arg0, T1 arg1, T2 arg2) { }
    }

    [Serializable]
    public class UnityEvent<T0, T1, T2, T3> : UnityEventBase
    {
        [RequiredByNativeCode]
        public UnityEvent() { }
        public void AddListener(UnityAction<T0, T1, T2, T3> call) { }
        public void RemoveListener(UnityAction<T0, T1, T2, T3> call) { }
        protected override MethodInfo FindMethod_Impl(string name, Type targetObjType) { throw null; }
        internal override BaseInvokableCall GetDelegate(object target, MethodInfo theFunction) { throw null; }
        public void Invoke(T0 arg0, T1 arg1, T2 arg2, T3 arg3) { }
    }

}
